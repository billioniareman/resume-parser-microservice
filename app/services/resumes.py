from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ParsedResume
from app.schemas.resume import ParseResponse
from app.services.embedding import generate_embedding


async def create_parsed_resume(
    parsed: ParseResponse,
    organization_id: UUID,
    db: AsyncSession,
) -> ParsedResume:
    embedding = await generate_embedding(parsed.raw_text or parsed.summary or "")
    row = ParsedResume(
        organization_id=organization_id,
        candidate_name=parsed.candidate_name,
        payload=parsed.model_dump(),
        raw_text=parsed.raw_text,
        embedding=embedding,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def get_parsed_resume(resume_id: UUID, organization_id: UUID, db: AsyncSession) -> ParsedResume | None:
    return await db.scalar(
        select(ParsedResume).where(
            ParsedResume.id == resume_id,
            ParsedResume.organization_id == organization_id,
        )
    )
