import json
import logging
import re
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMExtractionService:
    """Service for extracting structured data from resume text using LLM."""
    
    def __init__(self):
        self.groq_api_key = settings.groq_api_key
        self.api_url = "https://api.groq.com/openai/v1/chat/completions"
    
    def clean_json_response(self, response: str) -> dict:
        """Clean JSON response from LLM and parse it."""
        response = response.strip()
        
        # Remove markdown formatting
        response = re.sub(r"```json", "", response, flags=re.IGNORECASE)
        response = re.sub(r"```", "", response)
        
        response = response.strip()
        
        try:
            return json.loads(response)
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON returned from LLM: {e}")
            logger.error(f"Response content: {response}")
            raise Exception("Invalid JSON returned from LLM")
    
    async def extract_resume_data(self, resume_text: str) -> dict[str, Any]:
        """
        Extract structured resume data using Groq LLM.
        Returns a dictionary with all extracted fields in the new structured format.
        """
        if not self.groq_api_key:
            logger.warning("Groq API key not configured, skipping LLM extraction")
            return self._fallback_extraction(resume_text)
        
        prompt = self._build_extraction_prompt(resume_text)
        
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    self.api_url,
                    headers={
                        "Authorization": f"Bearer {self.groq_api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "llama-3.1-8b-instant",
                        "messages": [
                            {
                                "role": "system",
                                "content": "You are an expert ATS resume parser. Extract resume information into VALID JSON only. Return ONLY JSON, no markdown, no explanations."
                            },
                            {
                                "role": "user",
                                "content": prompt
                            }
                        ],
                        "temperature": 0
                    }
                )
                
                if response.status_code != 200:
                    logger.error(f"Groq API error: {response.status_code} - {response.text}")
                    return self._fallback_extraction(resume_text)
                
                result = response.json()
                content = result["choices"][0]["message"]["content"]
                
                # Clean and parse the JSON response
                extracted_data = self.clean_json_response(content)
                logger.info("LLM extraction successful")
                return extracted_data
                
        except Exception as e:
            logger.error(f"LLM extraction failed: {e}", exc_info=True)
            return self._fallback_extraction(resume_text)
    
    def _build_extraction_prompt(self, resume_text: str) -> str:
        """Build the improved prompt for LLM extraction."""
        schema = """You are an expert ATS resume parser.
Extract resume information into VALID JSON only.
Rules:
1. Return ONLY JSON
2. No markdown
3. No explanations
4. Missing fields should contain:
   - empty string ""
   - empty array []
   - empty object {}
5. Extract detailed information including descriptions, technologies, coursework
6. Be accurate and only extract information clearly present in the resume

Schema:
{
    "personal_info": {
        "full_name": "",
        "email": "",
        "phone": "",
        "linkedin": "",
        "github": "",
        "location": ""
    },
    "education": [
        {
            "institution": "",
            "degree": "",
            "field": "",
            "start_year": "",
            "end_year": "",
            "gpa": "",
            "score": "",
            "coursework": []
        }
    ],
    "experience": [
        {
            "company": "",
            "title": "",
            "start_date": "",
            "end_date": "",
            "description": [],
            "technologies": []
        }
    ],
    "projects": [
        {
            "name": "",
            "description": "",
            "technologies": []
        }
    ],
    "skills": {
        "technical": [],
        "soft": [],
        "tools": [],
        "languages": []
    },
    "certifications": [
        {
            "name": "",
            "title": "",
            "issuer": "",
            "date": ""
        }
    ],
    "achievements": [],
    "summary": ""
}

Resume Text:
"""
        return schema + resume_text
    
    def _fallback_extraction(self, resume_text: str) -> dict[str, Any]:
        """Fallback extraction when LLM is not available."""
        return {
            "personal_info": {
                "full_name": None,
                "email": None,
                "phone": None,
                "linkedin": None,
                "github": None,
                "location": None
            },
            "education": [],
            "experience": [],
            "projects": [],
            "skills": {
                "technical": [],
                "soft": [],
                "tools": [],
                "languages": []
            },
            "certifications": [],
            "achievements": [],
            "summary": resume_text[:500] if resume_text else ""
        }


# Global instance
llm_extraction_service = LLMExtractionService()
