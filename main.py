from fastapi import FastAPI
from app.api.v1 import auth
from app.api.v1 import resume
from app.api.v1 import skills
from app.api.v1 import jd
from app.core.config import settings
from app.core.middleware import TenantContextMiddleware

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(TenantContextMiddleware)

app.include_router(resume.router, prefix="/v1")
app.include_router(auth.router, prefix="/v1")
app.include_router(skills.router, prefix="/v1")
app.include_router(jd.router, prefix="/v1")

# Root health endpoint
@app.get("/healthz")
async def health_check():
    return {"status": "ok"}
