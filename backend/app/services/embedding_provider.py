import hashlib
import logging
import math
import re
from dataclasses import dataclass

from app.core.config import settings
from app.services.llm_provider import get_provider

logger = logging.getLogger(__name__)

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]{2,}")
DEFAULT_HASH_DIM = 1536


@dataclass(frozen=True)
class EmbeddingBatch:
    provider: str
    model: str
    dim: int
    vectors: list[list[float]]
    fallback_reason: str | None = None


def tokenize_text(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_PATTERN.findall(text)]


def _hashing_embed_text(text: str, dim: int = DEFAULT_HASH_DIM) -> list[float]:
    vector = [0.0] * dim
    tokens = tokenize_text(text)
    if not tokens:
        return vector

    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        weight = 1.0 + math.log(1 + len(token))
        vector[bucket] += sign * weight

    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [round(value / norm, 8) for value in vector]


def _hashing_embed_texts(texts: list[str], reason: str | None = None) -> EmbeddingBatch:
    vectors = [_hashing_embed_text(text) for text in texts]
    return EmbeddingBatch(
        provider="local_hashing",
        model=f"hashing-{DEFAULT_HASH_DIM}",
        dim=DEFAULT_HASH_DIM,
        vectors=vectors,
        fallback_reason=reason,
    )


def _extract_embedding_vector(item) -> list[float]:
    if isinstance(item, dict):
        return [float(value) for value in item.get("embedding", [])]
    return [float(value) for value in getattr(item, "embedding", [])]


def embed_texts(texts: list[str]) -> EmbeddingBatch:
    if not texts:
        return EmbeddingBatch(
            provider="local_hashing",
            model=f"hashing-{DEFAULT_HASH_DIM}",
            dim=DEFAULT_HASH_DIM,
            vectors=[],
        )

    if settings.embedding_provider not in {"openai", "gemini"}:
        return _hashing_embed_texts(
            texts,
            reason=f"Unsupported embedding provider: {settings.embedding_provider}",
        )

    try:
        from litellm import embedding

        provider = get_provider(settings.embedding_provider_name)
        model_prefix = "gemini" if settings.embedding_provider == "gemini" else "openai"
        response = embedding(
            model=f"{model_prefix}/{settings.embedding_model}",
            input=texts,
            api_key=settings.embedding_api_key or provider.api_key,
            api_base=settings.embedding_base_url or provider.base_url,
        )
        vectors = [_extract_embedding_vector(item) for item in response.data]
        dim = len(vectors[0]) if vectors else 0
        return EmbeddingBatch(
            provider=settings.embedding_provider,
            model=settings.embedding_model,
            dim=dim,
            vectors=vectors,
        )
    except Exception as exc:
        logger.warning("Embedding provider failed, fallback to local hashing: %s", exc)
        return _hashing_embed_texts(texts, reason=str(exc))
