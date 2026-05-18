from io import BytesIO
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token
from app.db.session import get_db
from main import app


class DummyDB:
    pass


@pytest.fixture(autouse=True)
def override_db():
    async def _get_db():
        yield DummyDB()

    app.dependency_overrides[get_db] = _get_db
    yield
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_all_endpoints_with_auth(monkeypatch: pytest.MonkeyPatch):
    org_id = uuid4()
    token = create_access_token("user-1", str(org_id), "admin")
    headers = {"Authorization": f"Bearer {token}"}

    async def fake_create(parsed, organization_id, _db):
        return SimpleNamespace(id=uuid4(), organization_id=organization_id, payload=parsed.model_dump())

    async def fake_get(resume_id, organization_id, _db):
        return SimpleNamespace(
            id=resume_id,
            organization_id=organization_id,
            payload={
                "candidate_name": "Jane",
                "emails": [],
                "phones": [],
                "skills": [],
                "experience": [],
                "education": [],
                "summary": "ok",
                "raw_text": "ok",
            },
        )

    async def fake_match(_jd, _top_k, _org, _db):
        return [{"resume_id": "1", "score": 0.9, "candidate_name": "Jane"}]

    monkeypatch.setattr("app.api.v1.resume.create_parsed_resume", fake_create)
    monkeypatch.setattr("app.api.v1.resume.get_parsed_resume", fake_get)
    monkeypatch.setattr("app.api.v1.resume.match_job_description", fake_match)
    async def fake_embedding(_text):
        return [0.1, 0.2]

    monkeypatch.setattr("app.api.v1.resume.generate_embedding", fake_embedding)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        parse_res = await client.post(
            "/v1/parse",
            headers=headers,
            files={"file": ("resume.txt", BytesIO(b"sample resume"), "text/plain")},
        )
        assert parse_res.status_code == 200
        resume_id = parse_res.json()["id"]

        get_res = await client.get(f"/v1/resume/{resume_id}", headers=headers)
        assert get_res.status_code == 200

        match_res = await client.post("/v1/match", headers=headers, json={"job_description": "python", "top_k": 1})
        assert match_res.status_code == 200

        emb_res = await client.post("/v1/embedding", headers=headers, json={"text": "hello"})
        assert emb_res.status_code == 200

        usage_res = await client.get("/v1/usage", headers=headers)
        assert usage_res.status_code == 200


@pytest.mark.asyncio
async def test_token_endpoint(monkeypatch: pytest.MonkeyPatch):
    fake_user = SimpleNamespace(id=uuid4(), organization_id=uuid4(), scope=SimpleNamespace(value="admin"))

    async def fake_authenticate(_u, _p, _db):
        return fake_user

    monkeypatch.setattr("app.api.v1.auth.authenticate_user", fake_authenticate)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/v1/auth/token", data={"username": "admin@x.com", "password": "secret"})
        assert response.status_code == 200
        assert "access_token" in response.json()
