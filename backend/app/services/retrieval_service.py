from ..config import settings
from .embedding_service import get_embedding_service
from .vector_store import get_vector_store

class RetrievalError(RuntimeError): pass

def retrieve(question: str,organization_id: int,top_k: int|None=None,ready_document_ids: list[str]|None=None) -> list[dict]:
    try:
        embedding=get_embedding_service().embed([question])[0]
        candidates=get_vector_store().search(organization_id,embedding,top_k or settings.rag_top_k,ready_document_ids=ready_document_ids)
    except Exception as exc: raise RetrievalError("Knowledge retrieval is temporarily unavailable") from exc
    max_distance=1.0-settings.rag_min_similarity
    return [chunk for chunk in candidates if chunk["distance"]<=max_distance]
