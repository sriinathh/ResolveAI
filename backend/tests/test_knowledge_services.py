from types import SimpleNamespace

import fitz
import pytest
from docx import Document

from app.services.document_loader import (
    DocumentExtractionError,
    OCRRequiredError,
    extract_docx,
    extract_pdf,
    extract_txt,
)
from app.services.document_management_service import (
    UploadValidationError,
    validate_upload,
)
from app.services.embedding_service import LocalEmbeddingService
from app.services.retrieval_service import retrieve
from app.services.text_chunker import chunk_pages
from app.services.document_loader import ExtractedPage
from app.services.vector_store import ChromaVectorStore


def test_extract_pdf_preserves_pages_and_reports_ocr(tmp_path):
    path = tmp_path / "policy.pdf"
    pdf = fitz.open()
    pdf.new_page().insert_text((72, 72), "Refunds are available within thirty days.")
    pdf.new_page().insert_text((72, 72), "Contact support for a return label.")
    pdf.save(path)
    pdf.close()
    pages = extract_pdf(path)
    assert [page.page_number for page in pages] == [1, 2]
    assert "thirty days" in pages[0].text

    empty = tmp_path / "scan.pdf"
    pdf = fitz.open()
    pdf.new_page()
    pdf.save(empty)
    pdf.close()
    with pytest.raises(OCRRequiredError, match="OCR"):
        extract_pdf(empty)


def test_extract_docx_includes_paragraphs_and_tables(tmp_path):
    path = tmp_path / "guide.docx"
    doc = Document()
    doc.add_paragraph("Customers may return unused items.")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Window"
    table.cell(0, 1).text = "30 days"
    doc.save(path)
    text = extract_docx(path)[0].text
    assert "unused items" in text
    assert "Window | 30 days" in text


def test_extract_txt_handles_utf8_and_empty_files(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_bytes(b"\xef\xbb\xbfHello\r\nworld")
    assert extract_txt(path)[0].text == "Hello\nworld"
    path.write_bytes(b" \n\t")
    with pytest.raises(DocumentExtractionError, match="empty"):
        extract_txt(path)


def test_upload_validation_rejects_mismatch_and_duplicate(tmp_path, monkeypatch, client):
    from app.config import settings

    monkeypatch.setattr(settings, "knowledge_upload_dir", tmp_path)
    with pytest.raises(UploadValidationError, match="supported"):
        validate_upload(b"MZ executable", "setup.exe")
    with pytest.raises(UploadValidationError, match="does not match"):
        validate_upload(b"not a pdf", "policy.pdf")
    with pytest.raises(UploadValidationError, match="empty"):
        validate_upload(b"", "empty.txt")

    from app.api import document_upload

    monkeypatch.setattr(document_upload, "process_document", lambda _document_id: None)
    payload = {"files": ("../refunds.txt", b"Returns accepted within 30 days.", "text/plain")}
    first = client.post("/api/knowledge-base/upload", headers=client.headers_by_role["admin"], files=payload)
    assert first.status_code == 202
    assert first.json()["documents"][0]["original_filename"] == "refunds.txt"
    duplicate = client.post("/api/knowledge-base/upload", headers=client.headers_by_role["admin"], files=payload)
    assert duplicate.status_code == 400 and "already been uploaded" in duplicate.text


def test_knowledge_base_permissions_and_org_scoped_document_access(tmp_path, monkeypatch, client):
    from app.api import document_upload

    monkeypatch.setattr(document_upload.settings, "knowledge_upload_dir", tmp_path)
    monkeypatch.setattr(document_upload, "process_document", lambda _document_id: None)
    upload = client.post(
        "/api/knowledge-base/upload",
        headers=client.headers_by_role["admin"],
        files={"files": ("policy.txt", b"Refunds within thirty days.", "text/plain")},
    )
    document_id = upload.json()["documents"][0]["id"]
    assert client.get("/api/knowledge-base/documents", headers=client.headers_by_role["customer"]).status_code == 200
    assert client.post(
        "/api/knowledge-base/upload",
        headers=client.headers_by_role["agent"],
        files={"files": ("other.txt", b"Not an admin.", "text/plain")},
    ).status_code == 403

    assert client.get("/api/knowledge-base/documents/nonexistent", headers=client.headers_by_role["customer"]).status_code == 404
    assert client.delete(f"/api/knowledge-base/documents/{document_id}", headers=client.headers_by_role["customer"]).status_code == 403
    deleted = []
    from app.api import knowledge_base
    monkeypatch.setattr(knowledge_base, "get_vector_store", lambda: SimpleNamespace(delete_document=deleted.append))
    assert client.delete(f"/api/knowledge-base/documents/{document_id}", headers=client.headers_by_role["admin"]).status_code == 204
    assert deleted == [document_id]
    assert not list(tmp_path.glob("*.txt"))


def test_rag_chat_persists_structured_sources_and_fallback(client, monkeypatch):
    from app.api import rag_chat
    from app.schemas.knowledge_base import RAGChatResponse, SourceReference

    source = SourceReference(document_id="doc", filename="refunds.pdf", page_number=3, chunk_index=4, excerpt="Refunds are available for 30 days.")
    monkeypatch.setattr(rag_chat, "answer_question", lambda _question, _organization_id, ticket, **kwargs: RAGChatResponse(
        answer="Refunds are available for 30 days.", sources=[source], grounded=True,
        escalation_required=False, conversation_id=ticket.id, ai_status="generated",
    ))
    ticket_id = client.test_ids["ticket"]
    response = client.post("/api/ai/rag-chat", headers=client.headers_by_role["customer"], json={"ticket_id": ticket_id, "message": "What is the refund window?"})
    assert response.status_code == 200 and response.json()["sources"][0]["page_number"] == 3
    messages = client.get(f"/api/tickets/{ticket_id}/messages", headers=client.headers_by_role["customer"]).json()
    assert messages[-1]["source_references"][0]["filename"] == "refunds.pdf"

    monkeypatch.setattr(rag_chat, "answer_question", lambda _question, _organization_id, ticket, **kwargs: RAGChatResponse(
        answer="I couldn't find sufficient information in the available company documents. Would you like me to connect you with a support agent?",
        sources=[], grounded=False, escalation_required=True, conversation_id=ticket.id, ai_status="no_context",
    ))
    fallback = client.post("/api/ai/rag-chat", headers=client.headers_by_role["customer"], json={"ticket_id": ticket_id, "message": "What is the delivery time to Mars?"})
    assert fallback.status_code == 200 and not fallback.json()["grounded"] and fallback.json()["sources"] == []
    assert client.post("/api/ai/rag-chat",headers=client.headers_by_role["agent"],json={"ticket_id":ticket_id,"message":"Staff should not use customer RAG"}).status_code==403


def test_chunking_uses_sentence_boundaries_and_overlap():
    page = ExtractedPage("First sentence. Second sentence. Third sentence. Fourth sentence.", 7)
    chunks = chunk_pages([page], chunk_words=4, overlap_words=2)
    assert len(chunks) >= 2
    assert all(chunk.page_number == 7 for chunk in chunks)
    assert chunks[0].text.endswith("Second sentence.")
    assert "Second sentence." in chunks[1].text


def test_local_embedding_service_validates_batched_dimensions():
    class Model:
        def encode(self, texts, **kwargs):
            return [[0.25] * 384 for _ in texts]

    service = LocalEmbeddingService(Model())
    vectors = service.embed(["refund window", "return label"])
    assert len(vectors) == 2 and len(vectors[0]) == 384


def test_chroma_persistence_org_filter_retrieval_and_delete(tmp_path):
    import chromadb
    from chromadb.config import Settings

    config = Settings(anonymized_telemetry=False)
    store = ChromaVectorStore(chromadb.PersistentClient(path=str(tmp_path), settings=config))
    chunks = [SimpleNamespace(text="Refunds are allowed for 30 days.", chunk_index=0, page_number=2)]
    store.upsert_document("doc-a", 1, "refunds.pdf", chunks, [[1.0, 0.0]])
    store.upsert_document("doc-b", 2, "other.pdf", chunks, [[1.0, 0.0]])
    assert store.health()
    assert [row["metadata"]["document_id"] for row in store.search(1, [1.0, 0.0], 5)] == ["doc-a"]
    store.delete_document("doc-a")
    assert store.search(1, [1.0, 0.0], 5) == []

    reopened = ChromaVectorStore(chromadb.PersistentClient(path=str(tmp_path), settings=config))
    assert len(reopened.search(2, [1.0, 0.0], 5)) == 1


def test_retrieval_uses_cosine_distance_threshold_and_org(monkeypatch):
    from app.config import settings
    from app.services import retrieval_service

    monkeypatch.setattr(retrieval_service.get_embedding_service(), "embed", lambda texts: [[0.0] * 384])
    monkeypatch.setattr(retrieval_service.get_vector_store(), "search", lambda org, embedding, top, **kwargs: [
        {"text": "relevant", "metadata": {"organization_id": org}, "distance": 0.2},
        {"text": "irrelevant", "metadata": {"organization_id": org}, "distance": 0.9},
    ])
    monkeypatch.setattr(settings, "rag_min_similarity", 0.35)
    assert [item["text"] for item in retrieve("refund", 4)] == ["relevant"]

