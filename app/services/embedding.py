import asyncio
import hashlib

try:
    from groq import Groq
except Exception:  # pragma: no cover
    Groq = None  # type: ignore

from app.core.config import settings

_model = None


def _local_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(settings.embedding_model)
    return _model


def _groq_embedding(text: str) -> list[float]:
    if not settings.groq_api_key or Groq is None:
        raise RuntimeError("Groq key not configured")
    client = Groq(api_key=settings.groq_api_key)
    response = client.embeddings.create(model="text-embedding-3-small", input=text)
    vector = response.data[0].embedding
    return [float(v) for v in vector]


def _local_embedding(text: str) -> list[float]:
    try:
        emb = _local_model().encode([text], normalize_embeddings=True)[0].tolist()
        return [float(v) for v in emb]
    except Exception:
        # Deterministic lightweight fallback when transformer model is unavailable.
        # Generate 384 dimensions by repeating and hashing
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        # Convert to 32 floats
        base_vector = [float(b) / 255.0 for b in digest]
        # Repeat to get 384 dimensions (32 * 12 = 384)
        full_vector = []
        for i in range(384):
            full_vector.append(base_vector[i % 32])
        return full_vector


async def generate_embedding(text: str) -> list[float]:
    try:
        return await asyncio.to_thread(_groq_embedding, text)
    except Exception:
        return await asyncio.to_thread(_local_embedding, text)
