import pytest

from app.services import embedding


@pytest.mark.asyncio
async def test_embedding_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _run() -> list[float]:
        return [0.1, 0.2]

    def fail_groq(_: str) -> list[float]:
        raise RuntimeError("no groq")

    monkeypatch.setattr(embedding, "_groq_embedding", fail_groq)
    monkeypatch.setattr(embedding, "_local_embedding", lambda _: [0.1, 0.2])
    result = await embedding.generate_embedding("hello")
    assert result == [0.1, 0.2]
