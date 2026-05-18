from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthContext, require_scope
from app.db.session import get_db
from app.services.skill_taxonomy import skill_taxonomy_service

router = APIRouter(tags=["skills"])


@router.post("/taxonomy/populate")
async def populate_taxonomy(
    context: AuthContext = Depends(require_scope("admin")),
    db: AsyncSession = Depends(get_db),
):
    """
    Populate the skill taxonomy database from the JSON file.
    Requires admin scope.
    """
    try:
        await skill_taxonomy_service.populate_database(db)
        return {"message": "Skill taxonomy populated successfully"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/taxonomy/stats")
async def get_taxonomy_stats(
    context: AuthContext = Depends(require_scope("read")),
    db: AsyncSession = Depends(get_db),
):
    """Get statistics about the skill taxonomy."""
    from sqlalchemy import select, func
    from app.db.models import SkillTaxonomy
    
    total_skills = await db.scalar(select(func.count()).select_from(SkillTaxonomy))
    
    # Get skills by category
    categories_result = await db.execute(
        select(SkillTaxonomy.category, func.count())
        .group_by(SkillTaxonomy.category)
    )
    categories = {row[0]: row[1] for row in categories_result}
    
    return {
        "total_skills": total_skills,
        "categories": categories
    }
