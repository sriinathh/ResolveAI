import os
from functools import lru_cache
from pathlib import Path
from typing import Any
from ..config import settings

class VectorStoreError(RuntimeError): pass

class ChromaVectorStore:
    def __init__(self, client=None, collection_name="resolveai_knowledge"):
        os.environ.setdefault("ANONYMIZED_TELEMETRY","False")
        try:
            if client is None:
                import chromadb
                Path(settings.chroma_persist_dir).mkdir(parents=True,exist_ok=True)
                client=chromadb.PersistentClient(path=str(settings.chroma_persist_dir))
            self.client=client
            self.collection=client.get_or_create_collection(name=collection_name,metadata={"hnsw:space":"cosine"})
        except Exception as exc: raise VectorStoreError("Persistent vector storage is unavailable") from exc
    def upsert_document(self,document_id: str,organization_id: int,filename: str,chunks: list[Any],embeddings: list[list[float]]) -> None:
        if len(chunks)!=len(embeddings): raise VectorStoreError("Chunk and embedding counts do not match")
        try:
            ids=[f"{document_id}:{chunk.chunk_index}" for chunk in chunks]
            metadata=[{"document_id":document_id,"organization_id":organization_id,"filename":filename,"chunk_index":chunk.chunk_index,**({"page_number":chunk.page_number} if chunk.page_number is not None else {})} for chunk in chunks]
            self.collection.upsert(ids=ids,documents=[chunk.text for chunk in chunks],metadatas=metadata,embeddings=embeddings)
        except Exception as exc: raise VectorStoreError("Could not store document chunks") from exc
    def search(self,organization_id: int,embedding: list[float],top_k: int,ready_document_ids: list[str]|None=None) -> list[dict]:
        try:
            if ready_document_ids is not None and not ready_document_ids:return []
            where={"organization_id":organization_id}
            if ready_document_ids is not None:where={"$and":[where,{"document_id":{"$in":ready_document_ids}}]}
            result=self.collection.query(query_embeddings=[embedding],n_results=top_k,where=where,include=["documents","metadatas","distances"])
            docs=(result.get("documents") or [[]])[0]; metadata=(result.get("metadatas") or [[]])[0]; distances=(result.get("distances") or [[]])[0]
            return [{"text":text,"metadata":meta,"distance":float(distance)} for text,meta,distance in zip(docs,metadata,distances)]
        except Exception as exc: raise VectorStoreError("Could not search the knowledge base") from exc
    def delete_document(self,document_id: str) -> None:
        try:self.collection.delete(where={"document_id":document_id})
        except Exception as exc:raise VectorStoreError("Could not delete document vectors") from exc
    def document_chunks(self,document_id: str,organization_id: int) -> list[str]:
        try:
            result=self.collection.get(where={"$and":[{"document_id":document_id},{"organization_id":organization_id}]},include=["documents","metadatas"])
            pairs=sorted(zip(result.get("metadatas") or [],result.get("documents") or []),key=lambda pair:pair[0].get("chunk_index",0))
            return [text for _,text in pairs]
        except Exception as exc:raise VectorStoreError("Could not read indexed document text") from exc
    def health(self) -> bool:
        try:self.collection.count();return True
        except Exception:return False

@lru_cache(maxsize=1)
def get_vector_store()->ChromaVectorStore:return ChromaVectorStore()
