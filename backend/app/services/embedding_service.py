from functools import lru_cache
from typing import Sequence
import numpy as np
from ..config import settings

class EmbeddingUnavailableError(RuntimeError): pass

class LocalEmbeddingService:
    dimension=384
    def __init__(self, model=None): self._model=model
    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model=SentenceTransformer(settings.embedding_model,device=settings.embedding_device,local_files_only=True)
            except Exception as exc:
                raise EmbeddingUnavailableError("The local embedding model could not be loaded or downloaded") from exc
            actual=self._model.get_sentence_embedding_dimension()
            if actual!=self.dimension: raise EmbeddingUnavailableError(f"Embedding model dimension {actual} does not match expected {self.dimension}")
        return self._model
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:return []
        try: vectors=self._load().encode(list(texts),batch_size=32,convert_to_numpy=True,normalize_embeddings=True,show_progress_bar=False)
        except EmbeddingUnavailableError: raise
        except Exception as exc: raise EmbeddingUnavailableError("Local embedding generation failed") from exc
        vectors=np.asarray(vectors,dtype=np.float32)
        if vectors.ndim!=2 or vectors.shape!=(len(texts),self.dimension) or not np.isfinite(vectors).all():
            raise EmbeddingUnavailableError("The local embedding model returned invalid vectors")
        return vectors.tolist()

@lru_cache(maxsize=1)
def get_embedding_service() -> LocalEmbeddingService:return LocalEmbeddingService()
