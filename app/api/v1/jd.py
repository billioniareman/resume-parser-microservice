from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthContext, require_scope
from app.db.session import get_db
from app.schemas.jd import JDResponse
from app.services.jd_parser import parse_jd

router = APIRouter(tags=["job-description"])


@router.post("/jdparser", response_model=JDResponse)
async def parse_jd_endpoint(
    file: UploadFile = File(...),
    context: AuthContext = Depends(require_scope("write")),
    db: AsyncSession = Depends(get_db),
):
    """Parse job description from uploaded file."""
    try:
        # Read file content
        content = await file.read()
        
        # If it's a PDF, save to temp file and parse
        if file.filename and file.filename.endswith('.pdf'):
            import tempfile
            import os
            
            # Save to temp file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_file:
                temp_file.write(content)
                temp_file_path = temp_file.name
            
            try:
                # Parse JD from PDF file
                parsed_data = parse_jd(temp_file_path)
            finally:
                # Clean up temp file
                os.unlink(temp_file_path)
        else:
            # Parse JD from text content
            text_content = content.decode('utf-8')
            parsed_data = parse_jd(text_content)
        
        return JDResponse(**parsed_data)
        
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/jdparser/text", response_model=JDResponse)
async def parse_jd_text_endpoint(
    jd_text: str,
    context: AuthContext = Depends(require_scope("write")),
    db: AsyncSession = Depends(get_db),
):
    """Parse job description from text."""
    try:
        parsed_data = parse_jd(jd_text)
        return JDResponse(**parsed_data)
        
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
