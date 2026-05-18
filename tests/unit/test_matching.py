import pytest

from app.services import matching


class _FakeResult:
    def all(self):
        class Row:
            id = "resume-1"
            candidate_name = "Alice"
            distance = 0.1

        return [Row()]


class _FakeDB:
    async def execute(self, *_args, **_kwargs):
        return _FakeResult()


@pytest.mark.asyncio
async def test_match_job_description(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_embedding(_: str) -> list[float]:
        return [0.1, 0.2, 0.3]

    monkeypatch.setattr(matching, "generate_embedding", fake_embedding)
    items = await matching.match_job_description("python role", 3, "org-1", _FakeDB())
    assert items[0].resume_id == "resume-1"
