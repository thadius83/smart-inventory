# Project: InventorySystem
# File:    import_router.py
# Date:    2026-01-02
# Summary: Import API endpoints - parse and execute imports, preserving per-item order metadata for multi-order imports.

"""
Import API endpoints - Universal text parser
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
import pdfplumber
import io
import logging
from pathlib import Path
from datetime import datetime
import os

try:
    from pdf2image import convert_from_bytes
    import pytesseract
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

from ..database import get_db
from ..services.import_service import ImportService
from ..utils.import_logger import ImportLogger
from ..schemas.import_schema import (
    ParseRequest,
    ImportPreviewSchema,
    ExecuteImportRequest,
    ExecuteImportResponse,
    ImportPreviewItemSchema,
    DuplicateMatchSchema
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/import", tags=["import"])
REQUEST_TIMEOUT_SECONDS = int(os.getenv("AI_REQUEST_TIMEOUT", "20"))  # tighter timeout to fail fast
JOB_TIMEOUT_SECONDS = int(os.getenv("IMPORT_JOB_TIMEOUT", "300"))  # watchdog for stuck jobs


@router.post("/parse", response_model=ImportPreviewSchema)
def parse_order_text(request: ParseRequest, db: Session = Depends(get_db)):
    """
    Parse pasted order/invoice text and generate import preview

    This endpoint:
    1. Uses AI to extract items from pasted text
    2. Categorizes each item automatically
    3. Detects potential duplicates
    4. Returns preview for user review before importing
    """
    import_service = ImportService(db)

    try:
        fail_stale_jobs(db)
        preview = import_service.parse_and_preview(
            text=request.text,
            source=request.source
        )

        if not preview.success:
            raise HTTPException(status_code=400, detail=preview.error)

        # Convert to Pydantic schema
        items_schema = []
        for item in preview.items:
            duplicate_schema = None
            if item.duplicate:
                duplicate_schema = DuplicateMatchSchema(
                    existing_item_id=item.duplicate.existing_item_id,
                    existing_sku=item.duplicate.existing_sku,
                    existing_title=item.duplicate.existing_title,
                    match_confidence=item.duplicate.match_confidence,
                    match_reason=item.duplicate.match_reason
                )

            items_schema.append(ImportPreviewItemSchema(
                title=item.title,
                sku=item.sku,
                quantity=item.quantity,
                price_per_unit=item.price_per_unit,
                category=item.category,
                subcategory=item.subcategory,
                attributes=item.attributes,
                tags=item.tags,
                suggested_location=item.suggested_location,

                # ✅ Preserve per-item order metadata
                order_id=item.order_id,
                supplier=item.supplier,
                product_url=item.product_url,
                image_url=item.image_url,
                product_id=item.product_id,
                order_date=item.order_date,

                duplicate=duplicate_schema,
                will_import=item.will_import
            ))

        return ImportPreviewSchema(
            order_info=preview.order_info,
            items=items_schema,
            total_items=preview.total_items,
            duplicate_count=preview.duplicate_count,
            new_items_count=preview.new_items_count,
            suggested_new_parents=preview.suggested_new_parents,
            success=preview.success,
            error=preview.error,
            error_type=preview.error_type,
            diagnostics=preview.diagnostics
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Parse failed: {str(e)}")


@router.post("/parse-pdf", response_model=ImportPreviewSchema)
async def parse_pdf(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Parse PDF invoice/order and generate import preview

    Accepts PDF file upload, extracts text, passes to AI parser.
    """
    logger = ImportLogger()
    fail_stale_jobs(db)
    logger.log_stage("pdf_upload", {"filename": file.filename, "content_type": file.content_type})

    # Validate file extension
    if not file.filename.lower().endswith('.pdf'):
        logger.log_error("Invalid file type", {"filename": file.filename})
        raise HTTPException(status_code=400, detail="File must be a PDF")

    # Validate content type
    if file.content_type not in ['application/pdf', 'application/x-pdf']:
        logger.log_error("Invalid content type", {"content_type": file.content_type})
        raise HTTPException(status_code=400, detail="Invalid content type. Must be application/pdf")

    try:
        content = await file.read()
        logger.log_stage("pdf_read", {"size_bytes": len(content)})

        # Validate file size (max 10MB)
        MAX_PDF_SIZE = 10 * 1024 * 1024  # 10MB
        if len(content) > MAX_PDF_SIZE:
            logger.log_error("File too large", {"size_bytes": len(content), "max_size": MAX_PDF_SIZE})
            raise HTTPException(status_code=400, detail=f"PDF file too large. Maximum size is {MAX_PDF_SIZE // (1024 * 1024)}MB")

        # Validate PDF magic bytes (PDF files start with "%PDF")
        if not content.startswith(b'%PDF'):
            logger.log_error("Invalid PDF format", {"header": content[:10]})
            raise HTTPException(status_code=400, detail="Invalid PDF file format")

        # Save PDF file for later reference
        pdf_dir = Path(__file__).parent.parent.parent / "data" / "pdfs"
        pdf_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_filename = "".join(c for c in file.filename if c.isalnum() or c in "._- ")[:50]
        pdf_filename = f"{timestamp}_{safe_filename}"
        pdf_path = pdf_dir / pdf_filename

        with open(pdf_path, "wb") as f:
            f.write(content)

        relative_path = f"data/pdfs/{pdf_filename}"
        logger.log_stage("pdf_saved", {"path": relative_path})

        # Extract text from PDF
        text_content = []
        extraction_start = datetime.now()
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    text_content.append(text)

        full_text = "\n\n".join(text_content) if text_content else ""
        logger.log_stage("pdf_text_extraction", {
            "method": "pdfplumber",
            "pages": len(text_content),
            "chars_extracted": len(full_text),
            "text_sample": full_text[:500] if full_text else "",
            "duration_seconds": (datetime.now() - extraction_start).total_seconds()
        })

        # If no text or too short, try OCR for image-based PDFs
        if len(full_text.strip()) < 50:
            if not OCR_AVAILABLE:
                raise HTTPException(
                    status_code=400,
                    detail=f"PDF appears image-based ({len(full_text)} chars extracted). OCR not available."
                )

            try:
                images = convert_from_bytes(content, dpi=300)
                ocr_text = []
                for img in images:
                    text = pytesseract.image_to_string(img)
                    if text.strip():
                        ocr_text.append(text)

                if ocr_text:
                    full_text = "\n\n".join(ocr_text)

            except Exception as e:
                raise HTTPException(
                    status_code=400,
                    detail=f"OCR failed: {str(e)}. Install tesseract-ocr system package if needed."
                )

        if len(full_text.strip()) < 50:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient text extracted ({len(full_text)} chars). PDF may be empty or corrupted."
            )

        import_service = ImportService(db)
        logger.log_stage("ai_parsing_start", {
            "source": f"pdf:{file.filename}",
            "text_chars": len(full_text),
            "timeout_seconds": REQUEST_TIMEOUT_SECONDS
        })

        try:
            preview = import_service.parse_and_preview(
                text=full_text,
                source=f"pdf:{file.filename}"
            )
        except Exception as e:
            logger.log_error("ai_parsing_timeout_or_error", {
                "error": str(e),
                "timeout_seconds": REQUEST_TIMEOUT_SECONDS
            })
            raise HTTPException(status_code=504, detail=f"AI parsing failed or timed out: {str(e)}")

        # Add PDF path to order_info for later storage
        if preview.success and preview.order_info:
            preview.order_info["source_file_path"] = relative_path

        logger.log_stage("ai_parsing_complete", {
            "success": preview.success,
            "items_found": preview.total_items,
            "order_info": preview.order_info,
            "duplicates": preview.duplicate_count
        })

        if not preview.success:
            logger.log_error("AI parsing failed", {"error": preview.error})
            raise HTTPException(
                status_code=400,
                detail=f"AI parsing failed: {preview.error or 'Empty response from AI. PDF text may not contain order/item data.'}"
            )

        # Convert to schema
        items_schema = []
        for item in preview.items:
            duplicate_schema = None
            if item.duplicate:
                duplicate_schema = DuplicateMatchSchema(
                    existing_item_id=item.duplicate.existing_item_id,
                    existing_sku=item.duplicate.existing_sku,
                    existing_title=item.duplicate.existing_title,
                    match_confidence=item.duplicate.match_confidence,
                    match_reason=item.duplicate.match_reason
                )

            items_schema.append(ImportPreviewItemSchema(
                title=item.title,
                sku=item.sku,
                quantity=item.quantity,
                price_per_unit=item.price_per_unit,
                category=item.category,
                subcategory=item.subcategory,
                attributes=item.attributes,
                tags=item.tags,
                suggested_location=item.suggested_location,

                # ✅ Preserve per-item order metadata
                order_id=item.order_id,
                supplier=item.supplier,
                product_url=item.product_url,
                image_url=item.image_url,
                product_id=item.product_id,
                order_date=item.order_date,

                duplicate=duplicate_schema,
                will_import=item.will_import
            ))

        return ImportPreviewSchema(
            order_info=preview.order_info,
            items=items_schema,
            total_items=preview.total_items,
            duplicate_count=preview.duplicate_count,
            new_items_count=preview.new_items_count,
            suggested_new_parents=preview.suggested_new_parents,
            success=preview.success,
            error=preview.error,
            error_type=preview.error_type,
            diagnostics=preview.diagnostics
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF parse failed: {str(e)}")


@router.post("/execute", response_model=ExecuteImportResponse)
def execute_import(request: ExecuteImportRequest, db: Session = Depends(get_db)):
    """
    Execute import of approved items
    """
    logger = ImportLogger()
    logger.log_stage("import_execution_request", {
        "order_number": request.order_info.get("order_number"),
        "total_items": len(request.items),
        "selected_indices": request.selected_indices
    })

    import_service = ImportService(db)

    try:
        # Convert request to preview format
        from ..services.import_service import ImportPreview, ImportPreviewItem, DuplicateMatch

        items = []
        for item_schema in request.items:
            duplicate = None
            if item_schema.duplicate:
                duplicate = DuplicateMatch(
                    existing_item_id=item_schema.duplicate.existing_item_id,
                    existing_sku=item_schema.duplicate.existing_sku,
                    existing_title=item_schema.duplicate.existing_title,
                    match_confidence=item_schema.duplicate.match_confidence,
                    match_reason=item_schema.duplicate.match_reason
                )

            items.append(ImportPreviewItem(
                title=item_schema.title,
                sku=item_schema.sku,
                quantity=item_schema.quantity,
                price_per_unit=item_schema.price_per_unit,
                category=item_schema.category,
                subcategory=item_schema.subcategory,
                attributes=item_schema.attributes,
                tags=item_schema.tags,
                suggested_location=item_schema.suggested_location,

                # ✅ Preserve per-item order metadata into execute_import()
                order_id=item_schema.order_id,
                supplier=item_schema.supplier,
                product_url=item_schema.product_url,
                image_url=item_schema.image_url,
                product_id=item_schema.product_id,
                order_date=item_schema.order_date,

                duplicate=duplicate,
                will_import=item_schema.will_import
            ))

        preview = ImportPreview(
            order_info=request.order_info,
            items=items,
            total_items=len(items),
            duplicate_count=sum(1 for i in items if i.duplicate),
            new_items_count=sum(1 for i in items if not i.duplicate),
            success=True
        )

        # Convert approved_parents from schema to dict format
        approved_parents_list = None
        if request.approved_parents:
            approved_parents_list = [
                {"name": p.name, "description": p.description}
                for p in request.approved_parents
            ]

        result = import_service.execute_import(
            preview=preview,
            items_to_import=request.selected_indices,
            conflict_resolutions=request.conflict_resolutions,
            logger=logger,
            inventory_id=request.inventory_id,
            item_inventories=request.item_inventories,
            approved_parents=approved_parents_list
        )

        logger.log_stage("import_execution_complete", {
            "imported_count": result["imported_count"],
            "failed_count": result["failed_count"],
            "imported_items": result["imported_items"],
            "log_file": logger.get_log_path()
        })

        return ExecuteImportResponse(**result)

    except Exception as e:
        logger.log_error("Import execution failed", {"error": str(e)})
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


@router.get("/health")
def import_health():
    """Health check for import service"""
    return {"status": "ok", "service": "import", "version": "1.0.0"}


def fail_stale_jobs(db: Session):
    """
    Mark processing/pending jobs as failed if they exceed JOB_TIMEOUT_SECONDS without completion.
    """
    from ..models.import_job import ImportJob
    cutoff = datetime.utcnow().timestamp() - JOB_TIMEOUT_SECONDS
    now_dt = datetime.utcnow()
    stale_jobs = db.query(ImportJob).filter(
        ImportJob.status.in_(["processing", "pending"])
    ).all()

    for job in stale_jobs:
        created_ts = job.created_at.timestamp() if job.created_at else 0
        if created_ts < cutoff:
            job.status = "failed"
            job.error = f"Watchdog timeout after {JOB_TIMEOUT_SECONDS}s"
            job.completed_at = now_dt
            job.system_locked = False
    db.commit()


@router.get("/jobs/stale-check")
def check_stale_jobs(db: Session = Depends(get_db)):
    """
    Manually trigger stale job check (optional hook).
    """
    fail_stale_jobs(db)
    return {"status": "ok", "checked": True, "timeout_seconds": JOB_TIMEOUT_SECONDS}
