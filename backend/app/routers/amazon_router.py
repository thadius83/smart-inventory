"""Amazon order history import router - 3-stage pipeline with background processing"""
import json
import uuid
import asyncio
from pathlib import Path
from typing import Dict, Any
from datetime import datetime
from fastapi import APIRouter, HTTPException, UploadFile, File, Depends, Form
from sqlalchemy.orm import Session

from ..database import get_db, DATA_DIR
from ..models.import_job import ImportJob
from ..services.amazon_service import AmazonService
from ..schemas.amazon_schema import (
    ParseResponse,
    CategorizeResponse,
    PreviewResponse,
    ExecuteImportResponse
)

router = APIRouter(prefix="/api/admin/amazon", tags=["amazon_import"])

# Global state for background jobs (process-scoped)
# NOTE: this is best-effort; primary truth is in the DB ImportJob row.
active_jobs: Dict[str, Dict[str, Any]] = {}

# Upload directory
UPLOAD_DIR = DATA_DIR / "amazon_uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================

def get_job_or_404(job_id: str, db: Session) -> ImportJob:
    """Get ImportJob or raise 404"""
    job = db.query(ImportJob).filter(ImportJob.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return job


# ==============================================================================
# ENDPOINTS
# ==============================================================================

@router.post("/upload")
async def upload_amazon_csv(
    file: UploadFile = File(...),
    force_reprocess: bool = Form(False),
    enable_write_lock: bool = Form(True),
    inventory_id: int = Form(1),
    db: Session = Depends(get_db)
):
    """
    Upload Amazon CSV and start background processing

    Args:
        file: CSV file from Amazon order history
        force_reprocess: Force re-categorization of existing items
        enable_write_lock: Enable system write-lock during processing
        inventory_id: Target inventory ID for imported items

    Returns:
        Job ID and initial status
    """
    # Validate file type
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only .csv files are allowed")

    try:
        # Ensure upload directory exists (it may have been cleaned)
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        # Read CSV content
        content = await file.read()
        csv_content = content.decode('utf-8')

        # Generate job ID
        job_id = str(uuid.uuid4())

        # Save uploaded file
        upload_file_path = UPLOAD_DIR / f"{job_id}.csv"
        upload_file_path.write_bytes(content)

        # Parse and check for existing items
        service = AmazonService(db)
        result = await service.parse_csv_and_check(
            csv_content=csv_content,
            force_reprocess=force_reprocess
        )

        total_items = len(result['items_to_process']) + len(result['items_skipped'])
        # Allow duplicate-only runs; only fail if literally nothing to process
        if total_items == 0:
            raise HTTPException(
                status_code=400,
                detail='No items to import. CSV may be empty or invalid.'
            )
        already_processed = len(result['items_skipped'])

        # Create ImportJob record
        job = ImportJob(
            job_id=job_id,
            source="amazon",
            filename=file.filename,
            total_items=total_items,
            status="categorizing",
            current_stage="categorization",
            items_processed=already_processed,
            items_skipped=result['skipped_count'],
            progress_percentage=(already_processed / total_items * 100.0) if total_items else 0.0,
            force_reprocess=force_reprocess,
            system_locked=enable_write_lock,
            inventory_id=inventory_id
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        # Store in active_jobs (for quick status checks)
        active_jobs[job_id] = {
            "job": job,
            "status": "categorizing",
            "current_stage": "categorization",
            "progress_percentage": job.progress_percentage,
            "total_items": total_items,
            "items_to_process": len(result['items_to_process']),
            "items_skipped": result['skipped_count'],
            "items_processed": already_processed
        }

        # Start background task with new database session
        async def run_categorization():
            from ..database import SessionLocal
            bg_db = SessionLocal()
            try:
                bg_service = AmazonService(bg_db)

                # Fetch job from background DB session
                bg_job = bg_db.query(ImportJob).filter(ImportJob.job_id == job_id).first()
                if not bg_job:
                    raise Exception(f"Job {job_id} not found in background task")

            # Update status to processing
                bg_job.status = "categorizing"
                bg_job.current_stage = "categorization"
                bg_job.progress_percentage = job.progress_percentage
                bg_job.items_processed = already_processed
                bg_db.commit()
                active_jobs[job_id]["status"] = "categorizing"
                active_jobs[job_id]["current_stage"] = "categorization"
                active_jobs[job_id]["progress_percentage"] = bg_job.progress_percentage
                active_jobs[job_id]["items_processed"] = bg_job.items_processed

                total_to_process = len(result['items_to_process'])

                def progress_callback(processed: int, total: int, item_title: str):
                    """Update progress for UI polling"""
                    # Cooperative cancel check
                    maybe_cancel = bg_db.query(ImportJob).filter(ImportJob.job_id == job_id).first()
                    if maybe_cancel and maybe_cancel.status == "failed" and maybe_cancel.error == "Cancelled by user":
                        raise asyncio.CancelledError("Job cancelled by user")

                    bg_job.items_processed = already_processed + processed
                    if total_items:
                        bg_job.progress_percentage = min(
                            100.0, (bg_job.items_processed / total_items) * 100.0
                        )
                    bg_db.commit()
                    active_jobs[job_id]["items_processed"] = bg_job.items_processed
                    active_jobs[job_id]["progress_percentage"] = bg_job.progress_percentage

                def cancelled():
                    j = bg_db.query(ImportJob).filter(ImportJob.job_id == job_id).first()
                    return j and j.status == "failed" and j.error == "Cancelled by user"

                # Run categorization in a worker thread to avoid blocking the event loop
                categorized_items = await asyncio.to_thread(
                    bg_service.categorize_and_fetch_images,
                    result['items_to_process'],
                    job_id,
                    progress_callback,
                    cancelled
                )

                # Finalize progress
                bg_job.items_processed = already_processed + len(categorized_items)
                bg_job.progress_percentage = 100.0 if total_items else 0.0
                bg_db.commit()
                active_jobs[job_id]["items_processed"] = bg_job.items_processed
                active_jobs[job_id]["progress_percentage"] = bg_job.progress_percentage

                # Generate preview
                preview_data = bg_service.generate_preview(
                    categorized_items=categorized_items,
                    default_inventory_id=inventory_id,
                    skipped_items=result['items_skipped']
                )

                # Save preview to file
                preview_dir = DATA_DIR / "amazon_jobs" / job_id
                preview_dir.mkdir(parents=True, exist_ok=True)
                preview_file = preview_dir / "preview.json"

                with open(preview_file, 'w', encoding='utf-8') as f:
                    json.dump(preview_data, f, indent=2)

                # Update job status
                bg_job.status = "preview_ready"
                bg_job.current_stage = "preview"
                bg_job.progress_percentage = 100.0
                bg_job.preview_file = str(preview_file.relative_to(DATA_DIR.parent))
                bg_db.commit()

                active_jobs[job_id]["status"] = "preview_ready"
                active_jobs[job_id]["current_stage"] = "preview"
                active_jobs[job_id]["progress_percentage"] = 100.0

            except asyncio.CancelledError:
                # Mark as cancelled
                mark_cancelled(job_id, bg_db)
                active_jobs[job_id]["status"] = "failed"
                active_jobs[job_id]["error"] = "Cancelled by user"
                print(f"Job {job_id} cancelled during categorization.")
            except Exception as e:
                print(f"Background task error: {e}")
                import traceback
                traceback.print_exc()

                # Fetch job again to update error status
                bg_job = bg_db.query(ImportJob).filter(ImportJob.job_id == job_id).first()
                if bg_job:
                    bg_job.status = "failed"
                    bg_job.error = str(e)
                    bg_job.system_locked = False  # Release write lock on error
                    bg_db.commit()
                active_jobs[job_id]["status"] = "failed"

            finally:
                # Failsafe: Ensure lock is always released
                bg_job = bg_db.query(ImportJob).filter(ImportJob.job_id == job_id).first()
                if bg_job and bg_job.system_locked and bg_job.status in ["preview_ready", "failed", "completed"]:
                    bg_job.system_locked = False
                    bg_db.commit()
                    print(f"⚠️ Failsafe: Released orphaned lock for job {job_id}")
                bg_db.close()

        asyncio.create_task(run_categorization())

        return {
            "success": True,
            "job_id": job_id,
            "status": "categorizing",
            "current_stage": "categorization",
            "progress_percentage": (already_processed / total_items * 100.0) if total_items else 0.0,
            "total_items": total_items,
            "items_processed": already_processed,
            "items_skipped": result['skipped_count'],
            "force_reprocess": force_reprocess,
            "system_locked": enable_write_lock,
            "message": f"File uploaded successfully. {result['skipped_count']} items will be skipped (already exist)."
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/cancel/{job_id}")
async def cancel_job(job_id: str, db: Session = Depends(get_db)):
    """
    Cancel an in-progress Amazon import job (best-effort).
    Marks job as failed/cancelled and releases system lock.
    """
    job = get_job_or_404(job_id, db)

    if job.status in ["completed", "failed", "preview_ready"]:
        raise HTTPException(status_code=400, detail=f"Cannot cancel job with status: {job.status}")

    mark_cancelled(job_id, db)
    return {"success": True, "message": f"Job {job_id} cancelled"}


@router.get("/status/{job_id}")
async def get_job_status(job_id: str, db: Session = Depends(get_db)):
    """
    Get current job status

    Returns:
        Job status with progress information
    """
    job = get_job_or_404(job_id, db)

    return {
        "job_id": job.job_id,
        "status": job.status,
        "current_stage": job.current_stage,
        "progress_percentage": job.progress_percentage,
        "items_processed": job.items_processed,
        "total_items": job.total_items,
        "items_skipped": job.items_skipped,
        "items_imported": job.items_imported,
        "items_failed": job.items_failed,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "error": job.error,
        "force_reprocess": job.force_reprocess,
        "system_locked": job.system_locked
    }


@router.get("/preview/{job_id}")
async def get_preview(job_id: str, db: Session = Depends(get_db)):
    """
    Get preview data (after categorization completes)

    Args:
        job_id: Job ID

    Returns:
        Preview data with categorized items
    """
    job = get_job_or_404(job_id, db)

    if job.status != "preview_ready":
        raise HTTPException(
            status_code=400,
            detail=f"Preview not ready. Current status: {job.status}"
        )

    if not job.preview_file:
        raise HTTPException(status_code=500, detail="Preview file path not set")

    # Load preview file
    if Path(job.preview_file).is_absolute():
        preview_path = Path(job.preview_file)
    else:
        project_root = DATA_DIR.parent
        preview_path = project_root / job.preview_file

    if not preview_path.exists():
        raise HTTPException(status_code=500, detail=f"Preview file not found: {preview_path}")

    try:
        with open(preview_path, 'r', encoding='utf-8') as f:
            preview_data = json.load(f)

        return {
            "success": True,
            "job_id": job_id,
            "preview_data": preview_data
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load preview: {str(e)}")


@router.post("/execute/{job_id}")
async def execute_import(
    job_id: str,
    request: Dict[str, Any],
    db: Session = Depends(get_db)
):
    """
    Execute database import from preview

    Creates Items, Orders, OrderItems, and Transactions
    """
    job = get_job_or_404(job_id, db)

    if job.status != "preview_ready":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot execute import. Current status: {job.status}"
        )

    try:
        service = AmazonService(db)

        # Get preview items from request
        preview_items = request.get('items', [])
        conflict_resolutions = request.get('conflict_resolutions', {})
        approved_parents = request.get('approved_parents')

        # Convert approved_parents if provided
        approved_parents_list = None
        if approved_parents:
            approved_parents_list = [
                {"name": p.get("name"), "description": p.get("description", "")}
                for p in approved_parents
            ]

        result = await service.execute_import(
            preview_items=preview_items,
            conflict_resolutions=conflict_resolutions,
            approved_parents=approved_parents_list
        )

        # Update job status
        job.status = "completed"
        job.items_imported = result['items_created'] + result['items_updated']
        job.items_failed = result['items_failed']
        job.completed_at = datetime.utcnow()
        job.progress_percentage = 100.0
        job.system_locked = False  # Release write lock on success
        db.commit()

        return result

    except Exception as e:
        job.status = "failed"
        job.error = str(e)
        job.system_locked = False  # Release write lock on failure
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))
def mark_cancelled(job_id: str, db: Session):
    """Mark job as cancelled/failed and release lock"""
    job = db.query(ImportJob).filter(ImportJob.job_id == job_id).first()
    if job:
        job.status = "failed"
        job.error = "Cancelled by user"
        job.completed_at = datetime.utcnow()
        job.system_locked = False
        db.commit()
    if job_id in active_jobs:
        active_jobs[job_id]["status"] = "failed"
        active_jobs[job_id]["error"] = "Cancelled by user"
