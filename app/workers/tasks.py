from app.workers.celery_app import celery_app


@celery_app.task(name="ocr_fallback")
def ocr_fallback_task(file_path: str) -> dict:
    return {"file_path": file_path, "status": "queued_for_ocr"}


@celery_app.task(name="llm_refinement")
def llm_refinement_task(raw_text: str) -> dict:
    return {"status": "queued_for_refinement", "preview": raw_text[:120]}
