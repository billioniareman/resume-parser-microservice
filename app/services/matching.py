from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ParsedResume
from app.schemas.resume import MatchItem
from app.services.embedding import generate_embedding


async def match_job_description(
    job_description: str,
    top_k: int,
    organization_id: str,
    db: AsyncSession,
) -> list[MatchItem]:
    query_embedding = await generate_embedding(job_description)
    # Convert list to string format for PostgreSQL vector type
    embedding_str = f"[{','.join(map(str, query_embedding))}]"
    sql = text(
        """
        SELECT id, candidate_name, (embedding <=> CAST(:embedding AS vector)) AS distance
        FROM parsed_resumes
        WHERE organization_id = :organization_id AND embedding IS NOT NULL
        ORDER BY embedding <=> CAST(:embedding AS vector)
        LIMIT :top_k
        """
    )
    rows = (await db.execute(sql, {"embedding": embedding_str, "top_k": top_k, "organization_id": organization_id})).all()
    return [
        MatchItem(resume_id=str(row.id), candidate_name=row.candidate_name, score=float(1 - row.distance))
        for row in rows
    ]
