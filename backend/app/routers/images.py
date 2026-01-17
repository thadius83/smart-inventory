"""
Image Management Router

Endpoints for uploading, deleting, and managing item images.
"""
from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.services.image_service import ImageService


router = APIRouter(prefix="/api/items", tags=["images"])


# Schemas
class ImageResponse(BaseModel):
    url: str
    thumbnail: str
    is_primary: bool
    source: str
    uploaded_at: str


class ReorderRequest(BaseModel):
    new_order: List[int]


# Endpoints
@router.post("/{item_id}/images", response_model=ImageResponse)
async def upload_image(
    item_id: int,
    file: UploadFile = File(...),
    set_as_primary: bool = False,
    db: Session = Depends(get_db)
):
    """Upload image for an item"""
    service = ImageService(db)
    result = await service.upload_image(item_id, file, set_as_primary)
    return result


@router.get("/{item_id}/images", response_model=List[ImageResponse])
def get_images(item_id: int, db: Session = Depends(get_db)):
    """Get all images for an item"""
    service = ImageService(db)
    return service.get_images(item_id)


@router.delete("/{item_id}/images/{index}")
def delete_image(item_id: int, index: int, db: Session = Depends(get_db)):
    """Delete image by index"""
    service = ImageService(db)
    service.delete_image(item_id, index)
    return {"success": True, "message": "Image deleted successfully"}


@router.put("/{item_id}/images/{index}/primary")
def set_primary_image(item_id: int, index: int, db: Session = Depends(get_db)):
    """Set image as primary"""
    service = ImageService(db)
    service.set_primary(item_id, index)
    return {"success": True, "message": "Primary image updated"}


@router.post("/{item_id}/images/reorder")
def reorder_images(
    item_id: int,
    request: ReorderRequest,
    db: Session = Depends(get_db)
):
    """Reorder images"""
    service = ImageService(db)
    service.reorder_images(item_id, request.new_order)
    return {"success": True, "message": "Images reordered successfully"}


class AddUrlRequest(BaseModel):
    url: str
    set_as_primary: bool = False


@router.post("/{item_id}/images/url", response_model=ImageResponse)
def add_image_url(
    item_id: int,
    request: AddUrlRequest,
    db: Session = Depends(get_db)
):
    """Add image by URL"""
    service = ImageService(db)
    result = service.add_image_url(item_id, request.url, request.set_as_primary)
    return result
