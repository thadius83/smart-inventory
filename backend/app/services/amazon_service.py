"""Amazon order history import service - 3-stage pipeline"""
import csv
import io
import uuid
import requests
import asyncio
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from ..database import DATA_DIR
from ..models.import_job import ImportJob
from ..models.item import Item
from ..models.category import Category
from ..models.tag import Tag
from ..models.order import Order, OrderItem
from ..models.transaction import Transaction
from .ai_service import AIService, CategorizationResult

logger = logging.getLogger(__name__)


class AmazonService:
    """
    Service for processing Amazon order history CSV imports with 3-stage pipeline:

    Stage 1: CSV Parse & AI Categorization
    Stage 2: Image Fetching & Preview
    Stage 3: Database Import
    """

    def __init__(self, db: Session):
        self.db = db
        self.ai_service = AIService(db)

    # ======================================================================
    # STAGE 0: CSV PARSING & INCREMENTAL CHECK
    # ======================================================================

    async def parse_csv_and_check(
        self,
        csv_content: str,
        force_reprocess: bool = False
    ) -> Dict[str, Any]:
        """
        Parse Amazon CSV and check which ASINs already exist

        Args:
            csv_content: Raw CSV string
            force_reprocess: If True, process all items regardless of existing ASINs

        Returns:
            {
                "items_to_process": List[Dict],
                "items_skipped": List[Dict],
                "skipped_count": int,
                "new_count": int,
                "orders": Dict[str, List[Dict]]  # Grouped by order_id
            }
        """
        # Parse CSV
        items = self._parse_csv(csv_content)

        if not items:
            return {
                "items_to_process": [],
                "items_skipped": [],
                "skipped_count": 0,
                "new_count": 0,
                "orders": {}
            }

        # Generate ASINs for checking
        asins_to_check = [item['asin'] for item in items]

        if force_reprocess:
            return {
                "items_to_process": items,
                "items_skipped": [],
                "skipped_count": 0,
                "new_count": len(items),
                "orders": self._group_by_order(items)
            }

        # Query database for existing ASINs
        existing_asins = self.db.query(Item.sku).filter(Item.sku.in_(asins_to_check)).all()
        existing_set = {s.sku for s in existing_asins}

        # Split items
        items_to_process = []
        items_skipped = []

        for item in items:
            if item['asin'] in existing_set:
                items_skipped.append(item)
            else:
                items_to_process.append(item)

        return {
            "items_to_process": items_to_process,
            "items_skipped": items_skipped,
            "skipped_count": len(items_skipped),
            "new_count": len(items_to_process),
            "orders": self._group_by_order(items_to_process)
        }

    def _parse_csv(self, csv_content: str) -> List[Dict]:
        """Parse Amazon order history CSV"""
        # Remove BOM if present
        if csv_content.startswith('\ufeff'):
            csv_content = csv_content[1:]

        items = []
        reader = csv.DictReader(io.StringIO(csv_content))

        for row in reader:
            # Skip Excel formula rows
            if row.get('order id', '').startswith('='):
                continue

            # Skip empty rows
            if not row.get('order id') or not row.get('ASIN'):
                continue

            # Parse price
            price_str = row.get('price', '$0.00')
            price = self._parse_price(price_str)

            # Parse quantity
            quantity = int(row.get('quantity', 1))

            items.append({
                'order_id': row['order id'],
                'order_url': row.get('order url', ''),
                'order_date': row.get('order date', ''),
                'quantity': quantity,
                'description': row.get('description', ''),
                'item_url': row.get('item url', ''),
                'price': price,
                'subscribe_save': row.get('subscribe & save', '0') == '1',
                'asin': row['ASIN'],
                'amazon_category': row.get('category', '')  # Optional category from Amazon
            })

        return items

    def _parse_price(self, price_str: str) -> float:
        """Parse price from '$16.95' to 16.95"""
        try:
            # Remove $ and convert to float
            return float(price_str.replace('$', '').strip())
        except (ValueError, AttributeError):
            return 0.0

    def _group_by_order(self, items: List[Dict]) -> Dict[str, List[Dict]]:
        """Group items by order_id"""
        orders = {}
        for item in items:
            order_id = item['order_id']
            if order_id not in orders:
                orders[order_id] = []
            orders[order_id].append(item)
        return orders

    # ======================================================================
    # STAGE 1: AI CATEGORIZATION & IMAGE FETCHING
    # ======================================================================

    def categorize_and_fetch_images(
        self,
        items: List[Dict],
        job_id: str,
        progress_callback: Optional[callable] = None,
        cancel_check: Optional[callable] = None
    ) -> List[Dict]:
        """
        Categorize items with AI and fetch product images

        Args:
            items: Parsed CSV items
            job_id: Import job ID for checkpointing
            progress_callback: Optional callback(current, total, item_title)

        Returns:
            List of categorized items with image URLs
        """
        categorized_items = []
        total = len(items)

        for idx, item in enumerate(items):
            if cancel_check and cancel_check():
                raise asyncio.CancelledError("Job cancelled by user")
            # Progress callback
            if progress_callback:
                progress_callback(idx + 1, total, item['description'])

            # AI categorization (or Digital for Kindle items)
            if 'Kindle' in item['description'] or 'eBook' in item['description']:
                # Kindle/eBook items → Digital category
                result = CategorizationResult(
                    category='Digital',
                    subcategory='eBooks',
                    confidence='high',
                    reasoning='Kindle/eBook purchase',
                    tags=['kindle', 'ebook', 'digital'],
                    success=True
                )
            else:
                result = self.ai_service.categorize_item(
                    title=item['description'],
                    attributes=item.get('amazon_category', '')
                )

            # Fetch product image
            image_url = self._fetch_product_image(item['asin'])

            categorized_item = {
                **item,
                'ai_category': result.category if result.success else None,
                'ai_subcategory': result.subcategory if result.success else None,
                'ai_confidence': result.confidence if result.success else None,
                'ai_tags': result.tags if result.success else [],
                'image_url': image_url,
                'sku': item['asin']  # Use ASIN as SKU
            }

            categorized_items.append(categorized_item)

            # Checkpoint every 10 items
            if (idx + 1) % 10 == 0:
                self._save_checkpoint(job_id, categorized_items)

        return categorized_items

    def _fetch_product_image(self, asin: str) -> Optional[str]:
        """
        Try to fetch product image using ASIN pattern

        Pattern: https://images-na.ssl-images-amazon.com/images/P/{ASIN}.01.jpg
        Success rate: ~50% (failures return single "." character)

        Returns:
            Image URL if successful, None if failed
        """
        try:
            image_url = f"https://images-na.ssl-images-amazon.com/images/P/{asin}.01.jpg"

            # Check if URL is valid (not the "." placeholder)
            response = requests.head(image_url, timeout=5)

            # If response is tiny (1 byte), it's the "." placeholder
            content_length = int(response.headers.get('content-length', 0))
            if content_length > 1024:  # Valid images are > 1KB
                return image_url

            # Fallback to GET (some servers block HEAD or omit content-length)
            resp_get = requests.get(image_url, timeout=8)
            if resp_get.status_code == 200:
                cl = int(resp_get.headers.get('content-length', 0))
                if cl > 1024 or resp_get.headers.get('content-type', '').startswith('image/'):
                    return image_url

            return None
        except Exception:
            return None

    def _save_checkpoint(self, job_id: str, items: List[Dict]):
        """Save progress checkpoint to file"""
        checkpoint_dir = Path(DATA_DIR) / "logs" / "imports"
        checkpoint_dir.mkdir(parents=True, exist_ok=True)

        checkpoint_file = checkpoint_dir / f"checkpoint_{job_id}.json"

        import json
        with open(checkpoint_file, 'w') as f:
            json.dump(items, f, indent=2)

    # ======================================================================
    # STAGE 2: PREVIEW GENERATION
    # ======================================================================

    def generate_preview(
        self,
        categorized_items: List[Dict],
        default_inventory_id: int,
        skipped_items: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        Generate preview data for user review

        Returns:
            {
                "items": List[Dict],  # Items with preview data
                "duplicate_count": int,
                "new_count": int,
                "total_value": float
            }
        """
        preview_items: List[Dict[str, Any]] = []
        duplicate_count = 0
        total_value = 0.0

        skipped_items = skipped_items or []

        # Fetch existing items for skipped ASINs to populate duplicate metadata
        skipped_asins = [item.get('asin') for item in skipped_items if item.get('asin')]
        existing_map = {}
        if skipped_asins:
            existing_items = self.db.query(Item).filter(Item.sku.in_(skipped_asins)).all()
            for existing in existing_items:
                existing_map[existing.sku] = existing

        # Prepare category lookup
        ai_categories = {c.name: c.id for c in self.db.query(Category).all()}

        # Build preview rows for items that were not processed (duplicates)
        for idx, item in enumerate(skipped_items):
            asin = item.get('asin')
            existing = existing_map.get(asin)
            duplicate_count += 1

            # Use existing item's primary image if available
            existing_image = None
            if existing and existing.images:
                imgs = existing.images
                if isinstance(imgs, str):
                    try:
                        imgs = json.loads(imgs)
                    except Exception:
                        imgs = None
                if isinstance(imgs, list) and imgs:
                    existing_image = imgs[0].get("url")

            # For duplicates, use existing item's category fields and tags directly (like AliExpress)
            cat_id = existing.category_id if existing else None
            category_display = existing.ai_category or "Uncategorized" if existing else "Uncategorized"
            subcategory_display = existing.ai_subcategory or "" if existing else ""

            # Extract tags from existing item
            tags_list = []
            if existing and hasattr(existing, "tags") and existing.tags:
                try:
                    tags_list = [getattr(tag, "name", "") for tag in existing.tags if getattr(tag, "name", "")]
                except Exception:
                    tags_list = []

            preview_items.append({
                **item,
                'original_index': idx,
                'sku': asin,
                'is_duplicate': True,
                'duplicate': {
                    'id': existing.id if existing else None,
                    'title': existing.title if existing else None,
                    'sku': existing.sku if existing else asin,
                    'category_id': existing.category_id if existing else None,
                    'inventory_id': existing.inventory_id if existing else default_inventory_id
                },
                'category_id': cat_id,
                'ai_category': category_display,  # Use existing item's ai_category
                'ai_subcategory': subcategory_display,  # Use existing item's ai_subcategory
                'ai_tags': tags_list,  # Use existing item's tags
                'inventory_id': existing.inventory_id if existing else default_inventory_id,
                'existing_category_id': existing.category_id if existing else None,
                'existing_inventory_id': existing.inventory_id if existing else None,
                'existing_item_id': existing.id if existing else None,
                'image_url': existing_image if existing_image else item.get('image_url'),
                'selected': False
            })

        # Build preview rows for newly categorized items

        for idx, item in enumerate(categorized_items):
            # Safety check in case DB changed after initial check
            is_duplicate = False
            existing_item = self.db.query(Item).filter(Item.sku == item['asin']).first()
            if existing_item:
                is_duplicate = True
                duplicate_count += 1

            category_id = None
            if item.get('ai_category') and item['ai_category'] in ai_categories:
                category_id = ai_categories[item['ai_category']]
            if existing_item and existing_item.category_id:
                category_id = existing_item.category_id

            existing_image = None
            if existing_item and existing_item.images:
                imgs = existing_item.images
                if isinstance(imgs, str):
                    try:
                        imgs = json.loads(imgs)
                    except Exception:
                        imgs = None
                if isinstance(imgs, list) and imgs:
                    existing_image = imgs[0].get("url")

            # For duplicates, use existing item's category fields and tags directly (like AliExpress)
            if is_duplicate and existing_item:
                category_display = existing_item.ai_category or "Uncategorized"
                subcategory_display = existing_item.ai_subcategory or ""
                # Extract tags from existing item
                tags_list = []
                try:
                    if hasattr(existing_item, "tags") and existing_item.tags:
                        tags_list = [getattr(tag, "name", "") for tag in existing_item.tags if getattr(tag, "name", "")]
                except Exception:
                    tags_list = []
            else:
                # For new items, use AI categorization
                category_display = item.get('ai_category')
                subcategory_display = item.get('ai_subcategory', '')
                tags_list = item.get('ai_tags', [])

            preview_items.append({
                **item,
                'original_index': idx + len(skipped_items),
                'is_duplicate': is_duplicate,
                'duplicate': {
                    'id': existing_item.id,
                    'title': existing_item.title,
                    'sku': existing_item.sku,
                    'category_id': existing_item.category_id,
                    'inventory_id': existing_item.inventory_id
                } if existing_item else None,
                'category_id': category_id,
                'ai_category': category_display,
                'ai_subcategory': subcategory_display,
                'ai_tags': tags_list,
                'inventory_id': default_inventory_id if not existing_item else existing_item.inventory_id,
                'existing_category_id': existing_item.category_id if existing_item else None,
                'existing_inventory_id': existing_item.inventory_id if existing_item else None,
                'existing_item_id': existing_item.id if existing_item else None,
                'image_url': item.get('image_url') or existing_image,
                'selected': not is_duplicate
            })

            if not is_duplicate:
                total_value += item['price'] * item['quantity']

        new_count = len([i for i in preview_items if not i.get("is_duplicate")])

        # Detect suggested new parent categories
        suggested_new_parents = self._detect_new_parent_categories(preview_items)

        return {
            "items": preview_items,
            "duplicate_count": duplicate_count,
            "new_count": new_count,
            "total_value": total_value,
            "suggested_new_parents": suggested_new_parents
        }

    # ======================================================================
    # STAGE 3: DATABASE IMPORT
    # ======================================================================

    async def execute_import(
        self,
        preview_items: List[Dict],
        progress_callback: Optional[callable] = None,
        conflict_resolutions: Optional[Dict[int, str]] = None,
        approved_parents: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        Execute database import from preview data

        Args:
            preview_items: Items from preview with user selections
            progress_callback: Optional callback(current, total, item_title)
            conflict_resolutions: Duplicate resolution strategy {index: "skip"|"update"|"create_new"}
            approved_parents: List of approved parent categories to create [{"name": str, "description": str}]

        Returns:
            {
                "success": bool,
                "items_created": int,
                "items_updated": int,
                "items_failed": int,
                "errors": List[str]
            }
        """
        import logging
        logger = logging.getLogger(__name__)

        items_created = 0
        items_updated = 0
        items_failed = 0
        errors = []

        if conflict_resolutions is None:
            conflict_resolutions = {}
        else:
            # Normalize keys to int to match preview indices
            conflict_resolutions = {int(k): v for k, v in conflict_resolutions.items()}

        # Pre-create approved parent categories
        if approved_parents:
            from ..models.category import Category

            # Deduplicate by name to prevent double-adding same parent
            seen_names = set()
            unique_parents = []
            for parent_data in approved_parents:
                if parent_data["name"] not in seen_names:
                    seen_names.add(parent_data["name"])
                    unique_parents.append(parent_data)

            logger.info(f"Pre-creating {len(unique_parents)} approved parent categories")
            for parent_data in unique_parents:
                existing = self.db.query(Category).filter(
                    Category.name == parent_data["name"],
                    Category.parent_id.is_(None)
                ).first()

                if not existing:
                    new_parent = Category(
                        name=parent_data["name"],
                        description=parent_data.get("description", ""),
                        icon="📦",
                        parent_id=None
                    )
                    self.db.add(new_parent)
                    logger.info(f"Created approved parent category: {parent_data['name']}")

            self.db.flush()  # Flush to get IDs but don't commit yet

        # Group items by order (track preview index for resolutions)
        orders_map = {}
        for idx, item in enumerate(preview_items):
            if not item.get('selected', True):
                continue

            order_id = item['order_id']
            if order_id not in orders_map:
                orders_map[order_id] = []
            item_copy = dict(item)
            item_copy["_preview_index"] = idx
            orders_map[order_id].append(item_copy)

        total = len([i for i in preview_items if i.get('selected', True)])
        current = 0

        # Process each order
        for order_id, order_items in orders_map.items():
            try:
                # Create or get Order
                order = self._get_or_create_order(order_items[0])

                # Process each item in order
                for item_data in order_items:
                    current += 1
                    if progress_callback:
                        progress_callback(current, total, item_data['description'])

                    try:
                        resolution = conflict_resolutions.get(item_data.get("_preview_index"), "create_new")
                        if item_data.get('is_duplicate'):
                            if resolution == "skip":
                                continue
                            if resolution == "create_new":
                                # Treat as new by forcing unique SKU suffix
                                base_sku = item_data.get("sku") or item_data.get("asin") or ""
                                new_sku = f"{base_sku}-copy-{uuid.uuid4().hex[:6]}" if base_sku else uuid.uuid4().hex[:8]
                                item_data["sku"] = new_sku
                                item_data["asin"] = new_sku  # ensure uniqueness in create
                                self._create_new_item(item_data, order)
                                items_created += 1
                            else:
                                # Update existing item
                                self._update_existing_item(item_data, order)
                                items_updated += 1
                        else:
                            # Create new item
                            self._create_new_item(item_data, order)
                            items_created += 1
                    except Exception as e:
                        items_failed += 1
                        errors.append(f"Failed to import {item_data['description']}: {str(e)}")

                self.db.commit()
            except Exception as e:
                self.db.rollback()
                items_failed += len(order_items)
                errors.append(f"Failed to import order {order_id}: {str(e)}")

        return {
            "success": items_failed == 0,
            "items_created": items_created,
            "items_updated": items_updated,
            "items_failed": items_failed,
            "errors": errors
        }

    def _get_or_create_category(self, category_name: str, subcategory_name: str = None) -> Optional[Category]:
        """
        Get or create category and subcategory using CategoryService (Sprint 12)

        Uses CategoryService for:
        - Fuzzy matching to reuse similar subcategories
        - Parent/child hierarchy with normalization
        - Automatic deduplication
        """
        if not category_name:
            return None

        # Use CategoryService for smart category management
        from .category_service import CategoryService
        cat_service = CategoryService(self.db)

        # If no subcategory provided, return parent category
        if not subcategory_name:
            # Get parent category (should exist if approved, else return None)
            parent = self.db.query(Category).filter(
                Category.name == category_name,
                Category.parent_id.is_(None)
            ).first()

            # Don't auto-create parent - it should have been pre-created if approved
            # If parent doesn't exist, return None (calling code will handle gracefully)
            if not parent:
                import logging
                logger = logging.getLogger(__name__)
                logger.warning(f"Parent category '{category_name}' not found - was not approved for creation")
            return parent

        # Get or create subcategory with deduplication and fuzzy matching
        category, was_created = cat_service.get_or_create_subcategory(
            parent_category_name=category_name,
            subcategory_name=subcategory_name
        )

        return category

    def _detect_new_parent_categories(self, preview_items: List[Dict]) -> List[Dict[str, Any]]:
        """
        Detect which parent categories from preview items don't exist in database yet

        Args:
            preview_items: List of preview items with ai_category/ai_subcategory

        Returns:
            List of suggested new parents with {name, description, items_count}
        """
        from ..models.category import Category
        from ..config.categories_schema import PARENT_CATEGORIES

        # Collect all unique parent categories from items
        parent_categories = {}
        for item in preview_items:
            parent_name = item.get("ai_category", "")
            if parent_name and parent_name not in parent_categories:
                parent_categories[parent_name] = 0
            if parent_name:
                parent_categories[parent_name] += 1

        print(f"[DEBUG Amazon] Parent categories found: {list(parent_categories.keys())}")

        # Check which ones don't exist in database
        suggested_parents = []
        for parent_name, items_count in parent_categories.items():
            # Check if parent exists in database
            existing = self.db.query(Category).filter(
                Category.name == parent_name,
                Category.parent_id.is_(None)
            ).first()

            print(f"[DEBUG Amazon] Checking parent '{parent_name}': exists={existing is not None}")

            if not existing:
                # Get description from hardcoded schema if available
                description = PARENT_CATEGORIES.get(parent_name, {}).get("description", "")
                if not description:
                    description = f"New category for {items_count} imported items"

                suggested_parents.append({
                    "name": parent_name,
                    "description": description,
                    "items_count": items_count
                })
                print(f"[DEBUG Amazon] Added '{parent_name}' to suggested parents")

        print(f"[DEBUG Amazon] Total suggested new parents: {len(suggested_parents)}")
        return suggested_parents

    def _get_category_display_path(self, category_id: Optional[int]) -> str:
        """
        Get full category display path from category_id

        Returns "Parent > Subcategory" or just "Parent" if no parent
        """
        if not category_id:
            return "Uncategorized"

        category = self.db.query(Category).filter(Category.id == category_id).first()
        if not category:
            return "Uncategorized"

        # If category has a parent, build full path
        if category.parent_id:
            parent = self.db.query(Category).filter(Category.id == category.parent_id).first()
            if parent:
                return f"{parent.name} > {category.name}"

        # Return just the category name (it's a parent category)
        return category.name

    def _get_or_create_order(self, item_data: Dict) -> Order:
        """Get existing order or create new one"""
        order_id = item_data.get('order_id') or f"amazon-import-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

        order = self.db.query(Order).filter(
            Order.order_number == order_id
        ).first()

        if order:
            # Ensure source is set for legacy records
            if not order.source:
                order.source = 'amazon'
            return order

        # Parse order date
        try:
            order_date_str = item_data.get('order_date') or ''
            order_date = datetime.strptime(order_date_str, '%Y-%m-%d') if order_date_str else datetime.utcnow()
        except Exception:
            order_date = datetime.now()

        order = Order(
            order_number=order_id,
            supplier='Amazon',
            source='amazon',
            order_date=order_date,
            total_cost=0.0  # Will be calculated from items
        )
        self.db.add(order)
        self.db.flush()

        return order

    def _create_new_item(self, item_data: Dict, order: Order):
        """Create new item and link to order"""
        # Get or create category
        category = None
        category_id = item_data.get('category_id')
        if isinstance(category_id, str) and category_id.isdigit():
            category_id = int(category_id)
        existing_category_id = item_data.get('existing_category_id')
        if isinstance(existing_category_id, str) and existing_category_id.isdigit():
            existing_category_id = int(existing_category_id)

        # Normalize AI category (skip "Uncategorized")
        ai_category_name = item_data.get('ai_category')
        if ai_category_name and str(ai_category_name).lower().startswith('uncategorized'):
            ai_category_name = None

        # Use user-override category if provided
        if category_id:
            category = self.db.query(Category).filter(Category.id == category_id).first()
        elif existing_category_id:
            category = self.db.query(Category).filter(Category.id == existing_category_id).first()
        elif item_data.get('duplicate') and item_data['duplicate'].get('category_id'):
            category = self.db.query(Category).filter(Category.id == item_data['duplicate']['category_id']).first()
        elif ai_category_name:
            # Look up category using parent/subcategory structure (Sprint 12)
            ai_subcategory = item_data.get('ai_subcategory')
            if ai_subcategory:
                category = self._get_or_create_category(ai_category_name, ai_subcategory)
            else:
                # Fallback to flat category lookup (legacy)
                category = self.db.query(Category).filter(
                    Category.name == ai_category_name
                ).first()
        else:
            # Fallback: attempt on-the-fly AI categorization when no category resolved (e.g., uncategorized duplicates)
            try:
                ai_result = self.ai_service.categorize_item(
                    title=item_data.get('description', ''),
                    attributes=item_data.get('amazon_category', '')
                )
                if ai_result and ai_result.success and ai_result.category:
                    # Use parent/subcategory structure (Sprint 12)
                    category = self._get_or_create_category(
                        ai_result.category,
                        ai_result.subcategory
                    )
                    item_data['ai_category'] = ai_result.category
                    item_data['ai_subcategory'] = ai_result.subcategory
                    item_data['ai_confidence'] = ai_result.confidence
            except Exception:
                pass

        # Create item
        item = Item(
            title=item_data['description'],
            sku=item_data.get('sku') or item_data.get('asin'),
            product_url=item_data.get('item_url'),
            category_id=category.id if category else None,
            inventory_id=item_data.get('inventory_id'),
            quantity_total=item_data['quantity'],
            quantity_available=item_data['quantity'],
            cost_per_unit=item_data['price'],
            currency='AUD',
            condition='digital' if 'Kindle' in item_data['description'] else 'new',
            ai_category=item_data.get('ai_category'),
            ai_subcategory=item_data.get('ai_subcategory'),
            ai_confidence=item_data.get('ai_confidence')
        )

        # Add image if available
        if item_data.get('image_url'):
            item.images = [{
                'url': item_data['image_url'],
                'is_primary': True,
                'source': 'amazon_asin',
                'uploaded_at': datetime.utcnow().isoformat()
            }]

        self.db.add(item)
        self.db.flush()

        # Create/link tags to item (from AI auto-generation)
        if item_data.get('ai_tags'):
            for tag_name in item_data['ai_tags']:
                tag_name = tag_name.strip().lower()
                if not tag_name:
                    continue

                # Get or create Tag
                tag = self.db.query(Tag).filter(Tag.name == tag_name).first()
                if not tag:
                    tag = Tag(name=tag_name, usage_count=0)
                    self.db.add(tag)
                    self.db.flush()

                # Link to item (avoid duplicates)
                if tag not in item.tags:
                    item.tags.append(tag)
                    tag.usage_count += 1

        # Create transaction for audit trail
        transaction = Transaction(
            item_id=item.id,
            transaction_type='add',
            quantity_change=item_data['quantity'],
            quantity_before=0,
            quantity_after=item_data['quantity'],
            reason='Amazon import',
            notes=f"Order: {item_data['order_id']}",
            reference_id=item_data['order_id'],
            reference_type='amazon_order'
        )
        self.db.add(transaction)

        # Create order item link
        order_item = OrderItem(
            order_id=order.id,
            item_id=item.id,
            quantity_ordered=item_data['quantity'],
            quantity_received=item_data['quantity'],
            price_per_unit=item_data['price']
        )
        self.db.add(order_item)

        # Update order total
        order.total_cost = (order.total_cost or 0.0) + (item_data['price'] * item_data['quantity'])

    def _update_existing_item(self, item_data: Dict, order: Order):
        """Update existing item quantity and link to order"""
        item = self.db.query(Item).filter(Item.sku == item_data['asin']).first()

        if not item:
            raise ValueError(f"Item with ASIN {item_data['asin']} not found")

        old_qty = item.quantity_available
        new_qty = old_qty + item_data['quantity']

        # Update quantities
        item.quantity_total += item_data['quantity']
        item.quantity_available = new_qty

        # Create transaction for audit trail
        transaction = Transaction(
            item_id=item.id,
            transaction_type='add',
            quantity_change=item_data['quantity'],
            quantity_before=old_qty,
            quantity_after=new_qty,
            reason='Amazon re-import (duplicate)',
            notes=f"Order: {item_data['order_id']}",
            reference_id=item_data['order_id'],
            reference_type='amazon_order'
        )
        self.db.add(transaction)

        # Create order item link
        order_item = OrderItem(
            order_id=order.id,
            item_id=item.id,
            quantity_ordered=item_data['quantity'],
            quantity_received=item_data['quantity'],
            price_per_unit=item_data['price']
        )
        self.db.add(order_item)

        # Update order total
        order.total_cost = (order.total_cost or 0.0) + (item_data['price'] * item_data['quantity'])
