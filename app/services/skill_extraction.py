import re
import logging
from typing import Optional

from app.services.skill_taxonomy import skill_taxonomy_service
from app.schemas.resume import LegacySkill

logger = logging.getLogger(__name__)


class SkillExtractionService:
    def __init__(self):
        self.taxonomy = skill_taxonomy_service
        self._build_keyword_index()
    
    def _build_keyword_index(self):
        """Build a simple keyword index for fast matching."""
        self.keyword_index = {}
        if self.taxonomy.taxonomy_data:
            for category, skills in self.taxonomy.taxonomy_data.items():
                for skill_data in skills:
                    skill_name = skill_data["skill"]
                    aliases = skill_data.get("aliases", [])
                    
                    # Add skill name
                    self.keyword_index[skill_name.lower()] = {
                        "skill": skill_name,
                        "category": category
                    }
                    
                    # Add aliases
                    for alias in aliases:
                        self.keyword_index[alias.lower()] = {
                            "skill": skill_name,
                            "category": category
                        }
    
    async def extract_skills(self, text: str, threshold: float = 0.85) -> list[LegacySkill]:
        """
        Extract skills from resume text using keyword matching first,
        then embedding-based matching for fuzzy matches.
        """
        logger.info(f"Starting skill extraction, text length: {len(text)}")
        
        if not text:
            logger.warning("Empty text provided for skill extraction")
            return []
        
        extracted_skills = []
        seen_skills = set()
        text_lower = text.lower()
        
        # Fast keyword matching first
        logger.info(f"Starting keyword matching with {len(self.keyword_index)} keywords")
        keyword_matches = 0
        for keyword, skill_info in self.keyword_index.items():
            # Check if keyword appears in text
            if keyword in text_lower:
                skill_name = skill_info["skill"]
                if skill_name not in seen_skills:
                    extracted_skills.append(
                        LegacySkill(
                            name=skill_name,
                            normalized=skill_name,
                            confidence=1.0  # Perfect match for keyword
                        )
                    )
                    seen_skills.add(skill_name)
                    keyword_matches += 1
        
        logger.info(f"Keyword matching found {keyword_matches} skills")
        
        # If we found skills with keyword matching, return early
        if extracted_skills:
            logger.info(f"Returning {len(extracted_skills)} skills from keyword matching")
            return extracted_skills
        
        # Fallback to embedding-based matching for fuzzy matches
        # Only process a limited number of phrases to avoid timeout
        logger.info("No keyword matches, trying embedding-based matching")
        sentences = self._split_into_phrases(text)[:20]  # Limit to 20 phrases
        logger.info(f"Processing {len(sentences)} phrases for embedding matching")
        
        embedding_matches = 0
        for phrase in sentences:
            # Skip very short phrases
            if len(phrase.strip()) < 3:
                continue
            
            # Try to match phrase to a skill
            match = await self.taxonomy.match_skill(phrase, threshold)
            
            if match and match["skill"] not in seen_skills:
                extracted_skills.append(
                    LegacySkill(
                        name=match["skill"],
                        normalized=match["skill"],
                        confidence=match["confidence"]
                    )
                )
                seen_skills.add(match["skill"])
                embedding_matches += 1
        
        logger.info(f"Embedding matching found {embedding_matches} skills")
        logger.info(f"Total skills extracted: {len(extracted_skills)}")
        
        return extracted_skills
    
    def _split_into_phrases(self, text: str) -> list[str]:
        """Split text into meaningful phrases for skill matching."""
        # Split by common delimiters
        phrases = re.split(r'[,;\n\r•\-\*]+', text)
        
        # Clean up phrases
        cleaned_phrases = []
        for phrase in phrases:
            phrase = phrase.strip()
            # Remove common prefixes
            phrase = re.sub(r'^(used|worked with|experience in|knowledge of|proficient in|skilled in|familiar with)\s*', '', phrase, flags=re.IGNORECASE)
            # Remove trailing periods and extra whitespace
            phrase = re.sub(r'\.$', '', phrase).strip()
            
            if len(phrase) > 2 and len(phrase) < 100:  # Reasonable length
                cleaned_phrases.append(phrase)
        
        return cleaned_phrases


# Global instance
skill_extraction_service = SkillExtractionService()
