import json
import logging
from typing import Any, Dict

from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)


class BaseParser:
    """Base class for all parsers."""
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
    
    def clean_json_response(self, response: str) -> Dict[str, Any]:
        """Clean and parse JSON response from LLM."""
        try:
            # Try to extract JSON from response
            if "```json" in response:
                start = response.find("```json") + 7
                end = response.find("```", start)
                json_str = response[start:end].strip()
            elif "{" in response and "}" in response:
                start = response.find("{")
                end = response.rfind("}") + 1
                json_str = response[start:end]
            else:
                json_str = response
            
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.error(f"Response was: {response}")
            return {}


class JDParser(BaseParser):
    """Job Description Parser using LLM."""
    
    def build_prompt(self, jd_text: str) -> str:
        """Build prompt for JD parsing."""
        return f"""
You are an expert Job Description parser.

Extract job description into structured JSON.

Return ONLY VALID JSON.
Schema:
{{
    "job_title": "",
    "company_name": "",
    "location": "",
    "employment_type": "",
    "experience_required": "",
    "education_required": [],
    "required_skills": [],
    "preferred_skills": [],
    "responsibilities": [],
    "tools_technologies": [],
    "soft_skills": [],
    "keywords": [],
    "salary_range": "",
    "job_summary": ""
}}

Job Description:
{jd_text}
"""
    
    def parse(self, text: str) -> Dict[str, Any]:
        """Parse job description text."""
        try:
            prompt = self.build_prompt(text)
            response = self.llm_service.generate(prompt)
            parsed_data = self.clean_json_response(response)
            
            logger.info(f"JD parsing successful, extracted {len(parsed_data)} fields")
            return parsed_data
            
        except Exception as e:
            logger.error(f"JD parsing failed: {e}", exc_info=True)
            return {}


class PDFTextExtractor:
    """Extract text from PDF files."""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
    
    def extract_text(self) -> str:
        """Extract text from PDF file."""
        try:
            import pymupdf4llm
            text = pymupdf4llm.to_text(self.file_path)
            logger.info(f"Extracted {len(text)} characters from PDF using pymupdf4llm")
            return text
        except Exception as e:
            logger.error(f"Failed to extract text with pymupdf4llm: {e}")
            try:
                # Fallback to PyMuPDF
                import fitz
                doc = fitz.open(self.file_path)
                text = ""
                for page in doc:
                    text += page.get_text()
                logger.info(f"Extracted {len(text)} characters from PDF using PyMuPDF fallback")
                return text
            except Exception as fallback_error:
                logger.error(f"Failed to extract text with fallback: {fallback_error}")
                return ""


def parse_jd(jd_text: str) -> Dict[str, Any]:
    """Parse job description from text or file path."""
    try:
        # Check if jd_text is a file path (ends with .pdf)
        if jd_text.endswith('.pdf'):
            extract = PDFTextExtractor(jd_text)
            jd_text = extract.extract_text()
        
        if not jd_text:
            logger.error("No JD text available for parsing")
            return {}
        
        llm_service = LLMService()
        parser = JDParser(llm_service)
        parsed_data = parser.parse(jd_text)
        
        return parsed_data
        
    except Exception as e:
        logger.error(f"JD parsing failed: {e}", exc_info=True)
        return {}
