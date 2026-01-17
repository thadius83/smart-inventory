"""
Image Upload and Management Service

Handles image uploads, thumbnail generation, and image metadata management for items.
"""
from typing import List, Dict, Optional, Tuple
from pathlib import Path
import uuid
import json
from datetime import datetime
from PIL import Image
from fastapi import UploadFile, HTTPException
from sqlalchemy.orm import Session

from app.models.item import Item
from app.database import DATA_DIR


class ImageService:
    """Service for managing item images"""

    # Configuration
    UPLOAD_DIR = DATA_DIR.parent / "backend" / "uploads" / "images"
    ORIGINALS_DIR = UPLOAD_DIR / "originals"
    THUMBNAILS_DIR = UPLOAD_DIR / "thumbnails"

    ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    THUMBNAIL_SIZE = (300, 300)
    MAX_IMAGES_PER_ITEM = 10

    def __init__(self, db: Session):
        self.db = db

        # Ensure directories exist
        self.ORIGINALS_DIR.mkdir(parents=True, exist_ok=True)
        self.THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)

    def _validate_file(self, file: UploadFile) -> None:
        """Validate uploaded file type and size"""
        # Check extension
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in self.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type. Allowed: {', '.join(self.ALLOWED_EXTENSIONS)}"
            )

        # Check file size
        file.file.seek(0, 2)  # Seek to end
        file_size = file.file.tell()
        file.file.seek(0)  # Reset to beginning

        if file_size > self.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Maximum size: {self.MAX_FILE_SIZE / 1024 / 1024}MB"
            )

    def _generate_filename(self, item_id: int, original_filename: str) -> str:
        """Generate unique filename: {item_id}_{uuid}_{original_name}"""
        file_ext = Path(original_filename).suffix.lower()
        unique_id = str(uuid.uuid4())[:8]
        safe_name = Path(original_filename).stem[:50]  # Limit length
        return f"{item_id}_{unique_id}_{safe_name}{file_ext}"

    def _create_thumbnail(self, original_path: Path, thumbnail_path: Path) -> None:
        """Create thumbnail preserving aspect ratio"""
        with Image.open(original_path) as img:
            # Convert RGBA to RGB if needed (for JPEG compatibility)
            if img.mode in ('RGBA', 'LA', 'P'):
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                img = background

            # Create thumbnail
            img.thumbnail(self.THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
            img.save(thumbnail_path, quality=85, optimize=True)

    def _get_item_images(self, item: Item) -> List[Dict]:
        """Get item's images as list of dicts"""
        if not item.images:
            return []

        if isinstance(item.images, str):
            try:
                return json.loads(item.images)
            except:
                return []

        return item.images if isinstance(item.images, list) else []

    def _set_item_images(self, item: Item, images: List[Dict]) -> None:
        """Set item's images (stores as JSON string)"""
        item.images = json.dumps(images) if images else None

    async def upload_image(
        self,
        item_id: int,
        file: UploadFile,
        set_as_primary: bool = False
    ) -> Dict:
        """
        Upload image for an item

        Returns:
            Dict with image metadata
        """
        # Get item
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")

        # Check image limit
        current_images = self._get_item_images(item)
        if len(current_images) >= self.MAX_IMAGES_PER_ITEM:
            raise HTTPException(
                status_code=400,
                detail=f"Maximum {self.MAX_IMAGES_PER_ITEM} images per item"
            )

        # Validate file
        self._validate_file(file)

        # Generate unique filename
        filename = self._generate_filename(item_id, file.filename)
        original_path = self.ORIGINALS_DIR / filename
        thumbnail_path = self.THUMBNAILS_DIR / filename

        # Save original
        content = await file.read()
        with open(original_path, "wb") as f:
            f.write(content)

        # Create thumbnail
        self._create_thumbnail(original_path, thumbnail_path)

        # Create image metadata
        image_data = {
            "url": f"/uploads/images/originals/{filename}",
            "thumbnail": f"/uploads/images/thumbnails/{filename}",
            "is_primary": set_as_primary or len(current_images) == 0,  # First image is primary
            "source": "user_upload",
            "uploaded_at": datetime.utcnow().isoformat()
        }

        # If setting as primary, unset other primary images
        if image_data["is_primary"]:
            for img in current_images:
                img["is_primary"] = False

        # Add to item's images
        current_images.append(image_data)
        self._set_item_images(item, current_images)
        self.db.commit()

        return image_data

    def delete_image(self, item_id: int, index: int) -> None:
        """Delete image by index"""
        # Get item
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")

        # Get images
        images = self._get_item_images(item)
        if index < 0 or index >= len(images):
            raise HTTPException(status_code=404, detail="Image not found")

        # Get image to delete
        image_to_delete = images[index]

        # Delete files
        filename = Path(image_to_delete["url"]).name
        original_path = self.ORIGINALS_DIR / filename
        thumbnail_path = self.THUMBNAILS_DIR / filename

        if original_path.exists():
            original_path.unlink()
        if thumbnail_path.exists():
            thumbnail_path.unlink()

        # Remove from list
        was_primary = image_to_delete.get("is_primary", False)
        images.pop(index)

        # If deleted primary image, set first remaining as primary
        if was_primary and images:
            images[0]["is_primary"] = True

        # Update item
        self._set_item_images(item, images)
        self.db.commit()

    def set_primary(self, item_id: int, index: int) -> None:
        """Set image as primary by index"""
        # Get item
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")

        # Get images
        images = self._get_item_images(item)
        if index < 0 or index >= len(images):
            raise HTTPException(status_code=404, detail="Image not found")

        # Update primary flags
        for i, img in enumerate(images):
            img["is_primary"] = (i == index)

        # Update item
        self._set_item_images(item, images)
        self.db.commit()

    def reorder_images(self, item_id: int, new_order: List[int]) -> None:
        """Reorder images by providing new index order"""
        # Get item
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")

        # Get images
        images = self._get_item_images(item)

        # Validate new order
        if len(new_order) != len(images):
            raise HTTPException(
                status_code=400,
                detail="New order must include all images"
            )

        if set(new_order) != set(range(len(images))):
            raise HTTPException(
                status_code=400,
                detail="Invalid order: must be permutation of indices"
            )

        # Reorder
        reordered = [images[i] for i in new_order]

        # Update item
        self._set_item_images(item, reordered)
        self.db.commit()

    def get_images(self, item_id: int) -> List[Dict]:
        """Get all images for an item"""
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")

        images = self._get_item_images(item)

        # Normalize old format images to new format
        normalized_images = []
        for img in images:
            # If image is in old format (missing new fields), normalize it
            if isinstance(img, dict):
                normalized_img = {
                    "url": img.get("url", ""),
                    "thumbnail": img.get("thumbnail", img.get("url", "")),  # Use url as thumbnail if missing
                    "is_primary": img.get("is_primary", False),
                    "source": img.get("source", "aliexpress"),  # Default to aliexpress for old images
                    "uploaded_at": img.get("uploaded_at", "2024-01-01T00:00:00")  # Default date
                }
                normalized_images.append(normalized_img)

        return normalized_images

    def add_image_url(
        self,
        item_id: int,
        url: str,
        set_as_primary: bool = False
    ) -> Dict:
        """
        Add image by URL

        Returns:
            Dict with image metadata
        """
        # Get item
        item = self.db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")

        # Check image limit
        current_images = self._get_item_images(item)
        if len(current_images) >= self.MAX_IMAGES_PER_ITEM:
            raise HTTPException(
                status_code=400,
                detail=f"Maximum {self.MAX_IMAGES_PER_ITEM} images per item"
            )

        # Create image metadata
        image_data = {
            "url": url,
            "thumbnail": url,  # Use same URL for thumbnail
            "is_primary": set_as_primary or len(current_images) == 0,  # First image is primary
            "source": "url",
            "uploaded_at": datetime.utcnow().isoformat()
        }

        # If setting as primary, unset other primary images
        if image_data["is_primary"]:
            for img in current_images:
                img["is_primary"] = False

        # Add to item's images
        current_images.append(image_data)
        self._set_item_images(item, current_images)
        self.db.commit()

        return image_data
