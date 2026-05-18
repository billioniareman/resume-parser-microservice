import json
from pathlib import Path
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import SkillTaxonomy
from app.services.embedding import generate_embedding


class SkillTaxonomyService:
    def __init__(self):
        self.taxonomy_data = None
        self.skill_embeddings = {}
        self._load_taxonomy()
    
    def _load_taxonomy(self):
        """Load skill taxonomy from JSON file."""
        taxonomy_path = Path(__file__).parent.parent.parent / "data" / "skills_taxonomy.json"
        if taxonomy_path.exists():
            with open(taxonomy_path, "r", encoding="utf-8") as f:
                self.taxonomy_data = json.load(f)
            print(f"Loaded {len(self.taxonomy_data)} skill categories")
        else:
            print(f"Warning: Taxonomy file not found at {taxonomy_path}")
            self.taxonomy_data = {}
    
    async def _precompute_embeddings(self):
        """Precompute embeddings for all skills and aliases."""
        if not self.taxonomy_data:
            return
        
        print("Precomputing skill embeddings...")
        for category, skills in self.taxonomy_data.items():
            for skill_data in skills:
                skill_name = skill_data["skill"]
                aliases = skill_data.get("aliases", [])
                
                # Embed skill name
                if skill_name not in self.skill_embeddings:
                    try:
                        self.skill_embeddings[skill_name.lower()] = await generate_embedding(skill_name)
                    except Exception as e:
                        print(f"Error embedding {skill_name}: {e}")
                
                # Embed aliases
                for alias in aliases:
                    if alias.lower() not in self.skill_embeddings:
                        try:
                            self.skill_embeddings[alias.lower()] = await generate_embedding(alias)
                        except Exception as e:
                            print(f"Error embedding {alias}: {e}")
        
        print(f"Precomputed {len(self.skill_embeddings)} embeddings")
    
    async def populate_database(self, db: AsyncSession):
        """Populate the database with skill taxonomy data."""
        if not self.taxonomy_data:
            print("No taxonomy data to populate")
            return
        
        count = 0
        for category, skills in self.taxonomy_data.items():
            for skill_data in skills:
                skill = skill_data["skill"]
                aliases = skill_data.get("aliases", [])
                
                # Check if skill already exists
                existing = await db.scalar(
                    select(SkillTaxonomy).where(SkillTaxonomy.skill == skill)
                )
                
                if not existing:
                    taxonomy_record = SkillTaxonomy(
                        skill=skill,
                        category=category,
                        aliases=aliases
                    )
                    db.add(taxonomy_record)
                    count += 1
        
        await db.commit()
        print(f"Inserted {count} skills into database")
    
    async def match_skill(self, text: str, threshold: float = 0.85) -> Optional[dict]:
        """
        Match text to a skill using embedding similarity.
        Returns the best matching skill if similarity exceeds threshold.
        """
        if not self.taxonomy_data:
            return None
        
        # Precompute embeddings if not done
        if not self.skill_embeddings:
            await self._precompute_embeddings()
        
        # Generate embedding for the input text
        text_embedding = await generate_embedding(text)
        best_match = None
        best_score = 0.0
        
        # Check against all precomputed embeddings
        text_lower = text.lower()
        
        for category, skills in self.taxonomy_data.items():
            for skill_data in skills:
                skill_name = skill_data["skill"]
                aliases = skill_data.get("aliases", [])
                
                # Check skill name
                if skill_name.lower() in self.skill_embeddings:
                    skill_embedding = self.skill_embeddings[skill_name.lower()]
                    similarity = self._cosine_similarity(text_embedding, skill_embedding)
                    
                    if similarity > best_score:
                        best_score = similarity
                        best_match = {
                            "skill": skill_name,
                            "category": category,
                            "confidence": similarity
                        }
                
                # Check aliases
                for alias in aliases:
                    if alias.lower() in self.skill_embeddings:
                        alias_embedding = self.skill_embeddings[alias.lower()]
                        similarity = self._cosine_similarity(text_embedding, alias_embedding)
                        
                        if similarity > best_score:
                            best_score = similarity
                            best_match = {
                                "skill": skill_name,
                                "category": category,
                                "confidence": similarity
                            }
        
        if best_score >= threshold:
            return best_match
        
        return None
    
    def _cosine_similarity(self, vec1: list[float], vec2: list[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = sum(a * a for a in vec1) ** 0.5
        magnitude2 = sum(b * b for b in vec2) ** 0.5
        
        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0
        
        return dot_product / (magnitude1 * magnitude2)


# Global instance
skill_taxonomy_service = SkillTaxonomyService()
