from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthContext, get_current_auth_context, require_scope
from app.db.session import get_db
from app.schemas.resume import EmbeddingRequest, EmbeddingResponse, MatchRequest, MatchResponse, ParseResponse, StoredResumeResponse
from app.services.embedding import generate_embedding
from app.services.matching import match_job_description
from app.services.parser import parse_resume
from app.services.resumes import create_parsed_resume, get_parsed_resume
from app.db.models import ParsedResume, UsageLog

router = APIRouter(tags=["resume"])


@router.post("/parse", response_model=StoredResumeResponse)
async def parse_endpoint(
    file: UploadFile = File(...),
    use_llm: bool = True,
    context: AuthContext = Depends(require_scope("write")),
    db: AsyncSession = Depends(get_db),
):
    try:
        parsed = await parse_resume(file, use_llm)
        row = await create_parsed_resume(parsed, context.organization_id, db)
        return StoredResumeResponse(
            id=row.id,
            organization_id=row.organization_id,
            embedding_id=str(row.id),
            **row.payload,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/resume/{resume_id}", response_model=StoredResumeResponse)
async def get_resume(
    resume_id: UUID,
    context: AuthContext = Depends(require_scope("read")),
    db: AsyncSession = Depends(get_db),
):
    row = await get_parsed_resume(resume_id, context.organization_id, db)
    if not row:
        raise HTTPException(status_code=404, detail="Resume not found")
    return StoredResumeResponse(id=row.id, organization_id=row.organization_id, **row.payload, embedding_id=str(row.id))


@router.post("/match", response_model=MatchResponse)
async def match_endpoint(
    request: MatchRequest,
    context: AuthContext = Depends(require_scope("read")),
    db: AsyncSession = Depends(get_db),
):
    matches = await match_job_description(request.job_description, request.top_k, str(context.organization_id), db)
    return MatchResponse(matches=matches)


@router.post("/embedding", response_model=EmbeddingResponse)
async def embedding_endpoint(
    request: EmbeddingRequest,
    _: AuthContext = Depends(require_scope("read")),
):
    emb = await generate_embedding(request.text)
    return EmbeddingResponse(embedding=emb)


@router.get("/usage")
async def usage_endpoint(context: AuthContext = Depends(get_current_auth_context), db: AsyncSession = Depends(get_db)):
    """Get usage statistics for the organization."""
    
    # Count total resumes parsed
    from sqlalchemy import select, func
    total_resumes = await db.scalar(
        select(func.count(ParsedResume.id))
        .where(ParsedResume.organization_id == context.organization_id)
    )
    
    # Get recent usage logs
    recent_logs = await db.execute(
        select(UsageLog)
        .where(UsageLog.organization_id == context.organization_id)
        .order_by(UsageLog.created_at.desc())
        .limit(100)
    )
    logs = recent_logs.scalars().all()
    
    # Calculate usage by endpoint
    usage_by_endpoint = {}
    for log in logs:
        endpoint = log.endpoint
        if endpoint not in usage_by_endpoint:
            usage_by_endpoint[endpoint] = {
                "count": 0,
                "status_codes": {}
            }
        
        usage_by_endpoint[endpoint]["count"] += 1
        status_code = log.status_code
        if status_code not in usage_by_endpoint[endpoint]["status_codes"]:
            usage_by_endpoint[endpoint]["status_codes"][status_code] = 0
        else:
            usage_by_endpoint[endpoint]["status_codes"][status_code] += 1
    
    return {
        "organization_id": str(context.organization_id),
        "usage": {
            "total_resumes": total_resumes or 0,
            "recent_requests": len(logs),
            "endpoints": usage_by_endpoint
        }
    }
