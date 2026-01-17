"""AliExpress bulk import router"""
import json
import uuid
import asyncio
import re
from pathlib import Path
from typing import Dict, Any
from datetime import datetime
from fastapi import APIRouter, HTTPException, UploadFile, File, Depends, Form
from sqlalchemy.orm import Session

from ..database import get_db, DATA_DIR
from ..models.import_job import ImportJob
from ..services.aliexpress_service import AliExpressService
from ..schemas.aliexpress_schema import (
    ImportJobStatus,
    AliExpressUploadResponse,
    AliExpressPreviewResponse,
    AliExpressExecuteRequest,
    AliExpressExecuteResponse
)

router = APIRouter(prefix="/api/admin/aliexpress", tags=["aliexpress-import"])

# Global state for background jobs (process-scoped)
active_jobs: Dict[str, Dict[str, Any]] = {}

# Upload directory
UPLOAD_DIR = DATA_DIR / "aliexpress_uploads"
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


def clean_json_string(json_str: str) -> str:
    """
    Clean common JSON formatting issues before parsing
    - Removes trailing commas before closing brackets/braces
    - Strips BOM and extra whitespace
    """
    # Remove UTF-8 BOM if present
    if json_str.startswith('\ufeff'):
        json_str = json_str[1:]

    # Remove trailing commas before ] or } (multiple passes for nested structures)
    # Note: JSON doesn't support comments, so we don't try to remove them
    prev_str = None
    while prev_str != json_str:
        prev_str = json_str
        # Pattern: comma followed by optional whitespace (including newlines) and closing bracket
        json_str = re.sub(r',\s*([}\]])', r'\1', json_str, flags=re.DOTALL)

    # Remove trailing whitespace and newlines
    json_str = json_str.strip()

    return json_str


# ==============================================================================
# ENDPOINTS
# ==============================================================================

@router.post("/upload", response_model=AliExpressUploadResponse)
async def upload_aliexpress_file(
    file: UploadFile = File(...),
    force_reprocess: bool = Form(False),
    enable_write_lock: bool = Form(True),
    inventory_id: int = Form(1),
    db: Session = Depends(get_db)
):
    """
    Upload AliExpress JSON and start background processing

    Args:
        file: JSON file from Chrome extension
        force_reprocess: Force re-categorization of existing items
        enable_write_lock: Enable system write-lock during processing
        inventory_id: Target inventory ID for imported items

    Returns:
        Job ID and initial status
    """
    # Validate file type
    if not file.filename.endswith('.json'):
        raise HTTPException(status_code=400, detail="Only .json files are allowed")

    try:
        # Read and validate JSON
        content = await file.read()
        try:
            # Decode bytes to string
            content_str = content.decode('utf-8')
            # Clean common JSON issues (trailing commas, BOM)
            cleaned_content = clean_json_string(content_str)
            # Parse JSON
            json_data = json.loads(cleaned_content)
        except json.JSONDecodeError as e:
            # Show context around error for debugging
            error_pos = e.pos if hasattr(e, 'pos') else None
            context = ""
            if error_pos and error_pos > 0:
                start = max(0, error_pos - 50)
                end = min(len(cleaned_content), error_pos + 50)
                context = f"\n\nContext around error:\n...{cleaned_content[start:end]}..."

            raise HTTPException(
                status_code=400,
                detail=f"Invalid JSON format at line {e.lineno}, column {e.colno}: {e.msg}.{context}\n\nPlease ensure the file is valid JSON exported from the Chrome extension."
            )
        except UnicodeDecodeError as e:
            raise HTTPException(status_code=400, detail=f"File encoding error: {str(e)}. Please ensure the file is UTF-8 encoded.")

        # Validate JSON structure (should be a list)
        if not isinstance(json_data, list):
            raise HTTPException(
                status_code=400,
                detail="JSON must be an array of items (Chrome extension export format)"
            )

        if len(json_data) == 0:
            raise HTTPException(status_code=400, detail="JSON file is empty")

        # Generate job ID
        job_id = str(uuid.uuid4())

        # Save uploaded file
        upload_file_path = UPLOAD_DIR / f"{job_id}.json"
        upload_file_path.write_bytes(content)

        # Run incremental check
        service = AliExpressService(db)
        check_result = await service.incremental_check(json_data, force_reprocess)

        # Create ImportJob record
        job = ImportJob(
            job_id=job_id,
            source="aliexpress",
            filename=file.filename,
            total_items=len(json_data),
            status="pending",
            items_processed=0,
            items_skipped=check_result["skipped_count"],
            progress_percentage=0.0,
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
            "status": "pending",
            "total_items": len(json_data),
            "items_to_process": len(check_result["items_to_process"]),
            "items_skipped": check_result["skipped_count"]
        }

        # Start background task with new database session
        async def run_pipeline():
            from ..database import SessionLocal
            bg_db = SessionLocal()
            try:
                bg_service = AliExpressService(bg_db)
                await bg_service.process_full_pipeline(
                    json_file_path=str(upload_file_path),
                    job_id=job_id,
                    force_reprocess=force_reprocess,
                    enable_write_lock=enable_write_lock
                )
            except Exception as e:
                print(f"Background task error: {e}")
                import traceback
                traceback.print_exc()
            finally:
                bg_db.close()

        asyncio.create_task(run_pipeline())

        return AliExpressUploadResponse(
            success=True,
            job_id=job_id,
            status="pending",
            total_items=len(json_data),
            items_to_process=len(check_result["items_to_process"]),
            items_skipped=check_result["skipped_count"],
            message=f"File uploaded successfully. {check_result['skipped_count']} items will be skipped (already exist)."
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("/status/{job_id}", response_model=ImportJobStatus)
async def get_job_status(job_id: str, db: Session = Depends(get_db)):
    """
    Get current status of background job

    Args:
        job_id: Job ID

    Returns:
        Current job status with progress
    """
    job = get_job_or_404(job_id, db)

    return ImportJobStatus(
        job_id=job.job_id,
        status=job.status,
        current_stage=job.current_stage,
        progress_percentage=job.progress_percentage,
        items_processed=job.items_processed,
        total_items=job.total_items,
        items_skipped=job.items_skipped,
        items_imported=job.items_imported,
        items_failed=job.items_failed,
        created_at=job.created_at,
        completed_at=job.completed_at,
        error=job.error,
        force_reprocess=job.force_reprocess,
        system_locked=job.system_locked
    )


@router.get("/preview/{job_id}", response_model=AliExpressPreviewResponse)
async def get_preview(job_id: str, db: Session = Depends(get_db)):
    """
    Get preview data (after Stage 2 completes)

    Args:
        job_id: Job ID

    Returns:
        Preview data in ImportPreview format
    """
    job = get_job_or_404(job_id, db)

    if job.status != "preview_ready":
        raise HTTPException(
            status_code=400,
            detail=f"Preview not ready. Current status: {job.status}"
        )

    if not job.preview_file:
        raise HTTPException(status_code=500, detail="Preview file path not set")

    # Load preview file - resolve relative to project root
    if Path(job.preview_file).is_absolute():
        preview_path = Path(job.preview_file)
    else:
        # Path is relative to project root (e.g., "data/aliexpress_jobs/...")
        project_root = DATA_DIR.parent
        preview_path = project_root / job.preview_file

    if not preview_path.exists():
        raise HTTPException(status_code=500, detail=f"Preview file not found: {preview_path}")

    try:
        with open(preview_path, 'r', encoding='utf-8') as f:
            preview_data = json.load(f)

        return AliExpressPreviewResponse(
            success=True,
            job_id=job_id,
            preview_data=preview_data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load preview: {str(e)}")


@router.post("/execute/{job_id}", response_model=AliExpressExecuteResponse)
async def execute_import(
    job_id: str,
    request: AliExpressExecuteRequest,
    db: Session = Depends(get_db)
):
    """
    Execute final import to database (Stage 3)

    Args:
        job_id: Job ID
        request: Selected items and inventory ID

    Returns:
        Import results
    """
    job = get_job_or_404(job_id, db)

    if job.status != "preview_ready":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot execute import. Current status: {job.status}"
        )

    # Load preview file - resolve relative to project root
    if not job.preview_file:
        raise HTTPException(status_code=500, detail="Preview file path not set")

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
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load preview: {str(e)}")

    # Execute import
    try:
        service = AliExpressService(db)

        # Convert item_inventories from dict with string keys to int keys if needed
        item_inv_map = None
        if request.item_inventories:
            item_inv_map = {int(k): int(v) for k, v in request.item_inventories.items()}

        # Convert item_categories similarly
        item_cat_map = None
        if request.item_categories:
            item_cat_map = {int(k): int(v) if v is not None else None for k, v in request.item_categories.items()}

        # Convert approved_parents from schema to dict format
        approved_parents_list = None
        if request.approved_parents:
            approved_parents_list = [
                {"name": p.name, "description": p.description}
                for p in request.approved_parents
            ]

        result = await service.execute_import(
            preview_data=preview_data,
            job_id=job_id,
            selected_indices=request.selected_indices,
            inventory_id=request.inventory_id,
            item_inventories=item_inv_map,
            item_categories=item_cat_map,
            conflict_resolutions=request.conflict_resolutions,
            approved_parents=approved_parents_list
        )

        # Update job status
        job.status = "completed"
        job.items_imported = result["items_imported"]
        job.items_failed = result["items_failed"]
        job.completed_at = datetime.now()
        job.system_locked = False  # Release lock
        db.commit()

        return AliExpressExecuteResponse(
            success=True,
            job_id=job_id,
            items_imported=result["items_imported"],
            items_failed=result["items_failed"],
            imported_items=result["imported_items"],
            message=f"Successfully imported {result['items_imported']} items"
        )

    except Exception as e:
        job.status = "failed"
        job.error = str(e)
        job.completed_at = datetime.now()
        job.system_locked = False  # Release lock
        db.commit()
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


@router.post("/cancel/{job_id}")
async def cancel_job(job_id: str, db: Session = Depends(get_db)):
    """
    Cancel a job and clean up associated files

    Args:
        job_id: Job ID

    Returns:
        Cancellation confirmation
    """
    job = get_job_or_404(job_id, db)

    # Allow cancelling any non-terminal job
    if job.status in ["completed", "failed"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel job with status: {job.status}"
        )

    # Clean up files
    files_deleted = []

    # Delete uploaded file
    upload_file = UPLOAD_DIR / f"{job_id}.json"
    if upload_file.exists():
        upload_file.unlink()
        files_deleted.append("upload")

    # Delete checkpoint file
    if job.checkpoint_file:
        checkpoint_path = Path(job.checkpoint_file)
        if checkpoint_path.exists():
            checkpoint_path.unlink()
            files_deleted.append("checkpoint")

    # Delete preview file
    if job.preview_file:
        if Path(job.preview_file).is_absolute():
            preview_path = Path(job.preview_file)
        else:
            preview_path = DATA_DIR.parent / job.preview_file

        if preview_path.exists():
            preview_path.unlink()
            files_deleted.append("preview")

        # Try to remove job directory if empty
        try:
            job_dir = preview_path.parent
            if job_dir.exists() and not any(job_dir.iterdir()):
                job_dir.rmdir()
                files_deleted.append("job_directory")
        except Exception:
            pass  # Directory not empty or other error

    # Update job status and release lock
    job.status = "failed"
    job.error = "Cancelled by user"
    job.completed_at = datetime.now()
    job.system_locked = False  # Release write lock
    db.commit()

    # Remove from active_jobs
    if job_id in active_jobs:
        del active_jobs[job_id]

    return {
        "success": True,
        "message": f"Job {job_id} cancelled and cleaned up",
        "files_deleted": files_deleted
    }


@router.post("/unlock")
async def manual_unlock(db: Session = Depends(get_db)):
    """
    Manually unlock the system by releasing all write locks

    Emergency endpoint to clear orphaned locks when jobs fail unexpectedly.
    This will set system_locked=False for all jobs regardless of status.

    Returns:
        Number of jobs unlocked
    """
    # Find all locked jobs
    locked_jobs = db.query(ImportJob).filter(ImportJob.system_locked == True).all()

    if not locked_jobs:
        return {
            "success": True,
            "message": "No locked jobs found. System is already unlocked.",
            "jobs_unlocked": 0
        }

    # Release all locks
    unlocked_count = 0
    unlocked_job_ids = []

    for job in locked_jobs:
        job.system_locked = False
        unlocked_count += 1
        unlocked_job_ids.append({
            "job_id": job.job_id,
            "status": job.status,
            "filename": job.filename,
            "created_at": job.created_at.isoformat()
        })

    db.commit()

    return {
        "success": True,
        "message": f"Successfully unlocked {unlocked_count} job(s)",
        "jobs_unlocked": unlocked_count,
        "unlocked_jobs": unlocked_job_ids
    }


@router.get("/list")
async def list_jobs(
    limit: int = 20,
    status: str = None,
    db: Session = Depends(get_db)
):
    """
    List recent import jobs

    Args:
        limit: Maximum number of jobs to return
        status: Filter by status (optional)

    Returns:
        List of jobs
    """
    query = db.query(ImportJob).order_by(ImportJob.created_at.desc())

    if status:
        query = query.filter(ImportJob.status == status)

    jobs = query.limit(limit).all()

    return {
        "jobs": [
            ImportJobStatus(
                job_id=job.job_id,
                status=job.status,
                current_stage=job.current_stage,
                progress_percentage=job.progress_percentage,
                items_processed=job.items_processed,
                total_items=job.total_items,
                items_skipped=job.items_skipped,
                items_imported=job.items_imported,
                items_failed=job.items_failed,
                created_at=job.created_at,
                completed_at=job.completed_at,
                error=job.error,
                force_reprocess=job.force_reprocess,
                system_locked=job.system_locked
            )
            for job in jobs
        ],
        "total": len(jobs)
    }
