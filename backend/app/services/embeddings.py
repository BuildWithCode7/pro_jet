import asyncio
import logging
from functools import lru_cache
from typing import Sequence

from app.services.tracing import step
from app.config import get_settings

logger = logging.getLogger("docops.embeddings")


class EmbeddingError(RuntimeError):
    """Raised when local embedding generation or dimension validation fails."""


class EmbeddingService:
    """
    Free local embedding provider powered by Sentence Transformers.
    Lazy-loads the model on first use and enforces vector dimension consistency
    so embeddings from incompatible models are never mixed in pgvector.
    """

    def __init__(self, model_name: str | None = None, expected_dim: int | None = None):
        settings = get_settings()
        self.provider = settings.EMBEDDING_PROVIDER
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self.expected_dim = expected_dim or settings.EMBEDDING_DIM
        self._model = None

    def _load_model(self):
        if self._model is None:
            if self.provider != "sentence-transformers":
                raise EmbeddingError(
                    f"Unsupported EMBEDDING_PROVIDER '{self.provider}'. "
                    "Use 'sentence-transformers' for zero-cost local embeddings."
                )
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise EmbeddingError(
                    "sentence-transformers is not installed. Run: pip install sentence-transformers"
                ) from exc

            logger.info("Loading local SentenceTransformer model=%s", self.model_name)
            self._model = SentenceTransformer(self.model_name)
            dim_getter = getattr(
                self._model,
                "get_embedding_dimension",
                getattr(self._model, "get_sentence_embedding_dimension", None),
            )
            model_dim = dim_getter() if dim_getter else None
            if model_dim is not None and model_dim != self.expected_dim:
                raise EmbeddingError(
                    f"Embedding dimension mismatch: model '{self.model_name}' produces "
                    f"{model_dim}-dim vectors, but EMBEDDING_DIM is configured as {self.expected_dim}. "
                    "Update EMBEDDING_DIM and run the database vector migration before indexing."
                )
        return self._model

    def _encode_sync(self, texts: Sequence[str]) -> list[list[float]]:
        model = self._load_model()
        vectors = model.encode(list(texts), normalize_embeddings=True)
        return [vec.tolist() for vec in vectors]

    @step("embed-text", "embedding")
    async def embed_text(self, text: str) -> list[float]:
        """Generate a normalized embedding vector for a single text string."""
        if not text or not text.strip():
            return [0.0] * self.expected_dim
        vectors = await asyncio.to_thread(self._encode_sync, [text])
        return vectors[0]

    @step("embed-batch", "embedding")
    async def embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        """Generate normalized embedding vectors for a batch of texts."""
        if not texts:
            return []
        return await asyncio.to_thread(self._encode_sync, list(texts))

    async def __call__(self, text: str) -> list[float]:
        return await self.embed_text(text)


@lru_cache
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()
