import os
import tempfile
import logging
import re

from fastapi import UploadFile

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# pymupdf4llm for PDF text extraction (works for both PDF and other formats via fallback)
try:
   import pymupdf4llm
except ImportError:
    pymupdf4llm = None  # type: ignore

# For DOCX extraction
try:
    import docx
except ImportError:
    docx = None  # type: ignore

from app.schemas.resume import ParseResponse
from app.services.skill_extraction import skill_extraction_service
from app.services.llm_extraction import llm_extraction_service


def _extract_emails(text: str) -> list[str]:
    """Extract email addresses from text."""
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    emails = re.findall(email_pattern, text, re.IGNORECASE)
    return list(set(emails))  # Remove duplicates


def _extract_phones(text: str) -> list[str]:
    """Extract phone numbers from text."""
    # Match various phone number formats
    phone_patterns = [
        r'\+?\d{1,3}[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',  # +1 (123) 456-7890
        r'\+?\d{1,3}[-.\s]?\d{3}[-.\s]?\d{3}[-.\s]?\d{4}',  # +1 123 456 7890
        r'\d{10}',  # 1234567890
        r'\(\d{3}\)\s*\d{3}[-.\s]?\d{4}',  # (123) 456-7890
    ]
    
    phones = []
    for pattern in phone_patterns:
        phones.extend(re.findall(pattern, text))
    
    # Clean and deduplicate
    cleaned_phones = []
    seen = set()
    for phone in phones:
        clean = re.sub(r'[^\d+]', '', phone)
        if len(clean) >= 10 and clean not in seen:
            seen.add(clean)
            cleaned_phones.append(phone)
    
    return cleaned_phones


def _extract_candidate_name(text: str) -> str | None:
    """Extract candidate name from the beginning of the resume."""
    # Usually the first line or first few words are the name
    lines = text.split('\n')
    for line in lines[:5]:  # Check first 5 lines
        line = line.strip()
        # Skip empty lines or very short lines
        if len(line) < 3:
            continue
        # Skip lines that look like headers, emails, or phone numbers
        if any(skip in line.lower() for skip in ['resume', 'cv', 'curriculum', 'email', 'phone', '@', 'summary', 'experience', 'education']):
            continue
        # Skip lines with too many numbers (likely phone numbers)
        if sum(c.isdigit() for c in line) > 3:
            continue
        # Skip lines that look like addresses
        if re.search(r'\d+\s+[A-Z][a-z]+\s+(Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr)', line, re.IGNORECASE):
            continue
        # If it looks like a name (2-3 words, mostly letters)
        words = line.split()
        if 2 <= len(words) <= 4 and all(word[0].isupper() for word in words if word):
            return line
    return None


def _extract_education(text: str) -> list[dict]:
    """Extract education information from text."""
    # Return empty list - let LLM handle education extraction
    # Regex-based extraction is too unreliable for this
    return []


def _extract_experience(text: str) -> list[dict]:
    """Extract work experience from text."""
    experience = []
    
    # Look for EXPERIENCE section (case sensitive to avoid matching other sections)
    lines = text.split('\n')
    in_experience_section = False
    current_entry = []
    
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        
        # Check if we're entering EXPERIENCE section
        if line_stripped.upper() == 'EXPERIENCE':
            in_experience_section = True
            continue
        
        # Check if we're leaving EXPERIENCE section (next major section)
        if in_experience_section:
            if line_stripped.upper() in ['EDUCATION', 'SKILLS', 'TECHNICAL SKILLS', 'PROJECTS', 'CERTIFICATIONS', 'SUMMARY']:
                break
            
            # If line is not empty, add to current entry
            if line_stripped:
                current_entry.append(line_stripped)
            # If line is empty and we have content, save the entry
            elif current_entry:
                entry_text = ' '.join(current_entry)
                if len(entry_text) > 20:
                    # Try to extract company and role from the entry
                    parts = entry_text.split('|')
                    company = parts[0].strip() if parts else entry_text
                    role = parts[1].strip() if len(parts) > 1 else ""
                    
                    experience.append({
                        "company": company,
                        "role": role,
                        "start_date": None,
                        "end_date": None,
                        "duration_months": None,
                        "seniority": None
                    })
                current_entry = []
    
    # Don't return anything if extraction failed - LLM will handle it better
    return []


async def _extract_text_from_file(file: UploadFile) -> str:
    """Read the uploaded file and extract raw text.
    Supports PDF (via pymupdf4llm) and DOCX (via python‑docx).
    """
    logger.info(f"Starting text extraction for file: {file.filename}")
    
    # Save to temporary file
    suffix = os.path.splitext(file.filename)[1].lower()
    logger.info(f"File extension: {suffix}")
    
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        while chunk := await file.read(1024 * 1024):
            tmp.write(chunk)
        tmp_path = tmp.name
        logger.info(f"File saved to temp path: {tmp_path}")

    try:
        if suffix in {".pdf", ".pdfa"}:
            logger.info("Processing as PDF file")
            if pymupdf4llm:
                # pymupdf4llm extracts directly from the PDF file path
                try:
                    logger.info("Attempting PDF extraction with pymupdf4llm")
                    text = pymupdf4llm.to_text(tmp_path)
                    logger.info(f"Extracted text length: {len(text)}")
                    logger.info(f"First 200 chars: {text[:200]}")
                    # Validate that we got actual text, not binary data
                    if not text or len(text) < 10:
                        raise ValueError("PDF extraction returned empty or invalid text")
                    # Check for binary content indicators
                    if text.startswith('%PDF') or '\x00' in text[:100]:
                        raise ValueError("PDF extraction returned binary data instead of text")
                    logger.info("PDF extraction successful")
                except Exception as e:
                    logger.error(f"PDF extraction failed: {e}", exc_info=True)
                    # Try fallback with PyMuPDF directly
                    try:
                        import fitz
                        logger.info("Attempting fallback with PyMuPDF (fitz)")
                        doc = fitz.open(tmp_path)
                        text = ""
                        for page in doc:
                            text += page.get_text()
                        doc.close()
                        logger.info(f"Fallback extraction length: {len(text)}")
                        if not text or '\x00' in text[:100]:
                            raise ValueError("Fallback extraction also failed")
                        logger.info("Fallback extraction successful")
                    except Exception as e2:
                        logger.error(f"Fallback PDF extraction also failed: {e2}", exc_info=True)
                        # Last resort: try to decode as text with error handling
                        text = tmp.read().decode('utf-8', errors='ignore')
                        # Remove binary characters
                        text = ''.join(char for char in text if ord(char) < 128)
                        if not text or len(text) < 10:
                            text = "Unable to extract text from PDF file"
                        logger.info("Using last resort fallback")
            else:
                logger.warning("pymupdf4llm not available, skipping PDF extraction")
                text = "PDF extraction library not available"
        elif suffix in {".docx", ".doc"}:
            logger.info("Processing as DOCX file")
            if docx:
                doc = docx.Document(tmp_path)
                text = "\n".join([para.text for para in doc.paragraphs])
                logger.info(f"DOCX extraction length: {len(text)}")
            else:
                logger.warning("docx library not available")
                text = "DOCX extraction library not available"
        else:
            # Fallback: treat as plain text
            logger.info(f"Processing as plain text file (extension: {suffix})")
            text = tmp.read().decode('utf-8', errors='ignore')
            # Remove binary characters
            text = ''.join(char for char in text if ord(char) < 128)
            logger.info(f"Plain text extraction length: {len(text)}")
    finally:
        # Clean up temporary file
        try:
            os.unlink(tmp_path)
            logger.info(f"Cleaned up temp file: {tmp_path}")
        except OSError as e:
            logger.error(f"Error cleaning up temp file: {e}")
    
    # Final validation
    if not text or len(text.strip()) < 5:
        logger.warning("Extracted text is too short, using placeholder")
        text = "Unable to extract text from file"
    
    logger.info(f"Final text length: {len(text)}")
    return text


async def parse_resume(file: UploadFile, use_llm: bool = True) -> ParseResponse:
    """
    Parse resume and return structured data.
    Always uses LLM extraction for better structured results.
    """
    raw_text = await _extract_text_from_file(file)
    
    logger.info("Starting LLM-based resume extraction")
    
    # Always use LLM extraction for better structured results
    extracted_data = await llm_extraction_service.extract_resume_data(raw_text)
    
    # Ensure the extracted data matches our expected structure
    if not extracted_data:
        logger.warning("LLM extraction returned empty data, using fallback")
        extracted_data = llm_extraction_service._fallback_extraction(raw_text)
    
    # Create ParseResponse with the structured data
    return ParseResponse(
        personal_info=extracted_data.get("personal_info", {}),
        education=extracted_data.get("education", []),
        experience=extracted_data.get("experience", []),
        projects=extracted_data.get("projects", []),
        skills=extracted_data.get("skills", {}),
        certifications=extracted_data.get("certifications", []),
        achievements=extracted_data.get("achievements", []),
        summary=extracted_data.get("summary", ""),
        raw_text=raw_text
    )
