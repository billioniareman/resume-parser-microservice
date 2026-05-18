from io import BytesIO

import pytest
from starlette.datastructures import UploadFile

from app.services.parser import parse_resume


@pytest.mark.asyncio
async def test_parse_resume_text_file() -> None:
    file = UploadFile(filename="sample.txt", file=BytesIO(b"Jane Doe\nPython Developer"))
    parsed = await parse_resume(file, use_llm=False)
    assert "Jane Doe" in (parsed.raw_text or "")
