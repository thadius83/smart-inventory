"""AliExpress bulk import service - Replicates 3-stage manual workflow"""
import json
import uuid
import asyncio
import logging
from pathlib import Path
from typing import List, Dict, Any, Callable, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from ..database import DATA_DIR
from ..models.import_job import ImportJob
from ..models.item import Item
from ..models.category import Category
from ..models.order import Order, OrderItem
from ..models.transaction import Transaction
from ..models.tag import Tag
from .ai_service import AIService

logger = logging.getLogger(__name__)


class AliExpressService:
    """
    Service for processing AliExpress bulk imports with 3-stage pipeline:

    Stage 1: AI Categorization (from process_aliexpress.py)
    Stage 2: Parsing & Preview (from parse_to_json.py)
    Stage 3: Database Import (from import_from_preview.py)
    """

    def __init__(self, db: Session):
        self.db = db
        self.ai_service = AIService(db)

    # ======================================================================
    # STAGE 0: INCREMENTAL CHECK (Pre-filter existing SKUs)
    # ======================================================================

    async def incremental_check(
        self,
        json_items: List[Dict],
        force_reprocess: bool = False
    ) -> Dict[str, Any]:
        """
        Check which SKUs already exist in database

        Args:
            json_items: Raw Chrome extension JSON items
            force_reprocess: If True, process all items regardless of existing SKUs

        Returns:
            {
                "items_to_process": List[Dict],  # Items to process through AI
                "items_skipped": List[Dict],      # Existing items (if not force_reprocess)
                "skipped_count": int,
                "new_count": int
            }
        """
        # Generate SKUs for all items
        skus_to_check = []
        item_sku_map = {}  # Map SKU -> item

        for item in json_items:
            sku = self._generate_sku(item)
            skus_to_check.append(sku)
            item_sku_map[sku] = item

        if force_reprocess:
            # Process all items
            return {
                "items_to_process": json_items,
                "items_skipped": [],
                "skipped_count": 0,
                "new_count": len(json_items)
            }

        # Query database for existing SKUs
        existing_skus = self.db.query(Item.sku).filter(Item.sku.in_(skus_to_check)).all()
        existing_set = {s.sku for s in existing_skus}

        # Split items
        items_to_process = []
        items_skipped = []

        for sku, item in item_sku_map.items():
            if sku in existing_set:
                items_skipped.append(item)
            else:
                items_to_process.append(item)

        return {
            "items_to_process": items_to_process,
            "items_skipped": items_skipped,
            "skipped_count": len(items_skipped),
            "new_count": len(items_to_process)
        }

    # ======================================================================
    # STAGE 1: AI CATEGORIZATION
    # ======================================================================

    async def categorize_batch(
        self,
        items: List[Dict],
        job_id: str,
        progress_callback: Optional[Callable] = None
    ) -> List[Dict]:
        """
        Batch AI categorization with checkpoint support

        Args:
            items: Items to categorize
            job_id: Job ID for checkpoint files
            progress_callback: Optional callback(items_processed, total_items)

        Returns:
            List of items enriched with AI fields:
                - ai_category
                - ai_subcategory
                - ai_tags
                - ai_confidence
                - ai_reasoning
                - ai_success
        """
        import asyncio

        checkpoint_interval = 10  # Save every 10 items
        total_items = len(items)
        enriched_items = []
        start_index = 0

        # Try to load checkpoint
        checkpoint = self._load_checkpoint(job_id, "categorization_checkpoint.json")
        if checkpoint:
            start_index = checkpoint.get("last_index", 0) + 1
            enriched_items = checkpoint.get("results", [])
            print(f"Resuming categorization from item {start_index + 1}/{total_items}")

        # If already completed
        if start_index >= total_items:
            return enriched_items

        # Process items
        successful = 0
        failed = 0

        try:
            for i in range(start_index, total_items):
                item = items[i]
                title = item.get("title", "")
                attributes = item.get("attributes", "")

                # Call AI service
                categorization = self.ai_service.categorize_item(title, attributes)

                # Enrich item
                enriched_item = item.copy()
                enriched_item["ai_category"] = categorization.category
                enriched_item["ai_subcategory"] = categorization.subcategory
                enriched_item["ai_confidence"] = categorization.confidence
                enriched_item["ai_tags"] = categorization.tags
                enriched_item["ai_reasoning"] = categorization.reasoning
                enriched_item["ai_success"] = categorization.success

                if categorization.error:
                    enriched_item["ai_error"] = categorization.error

                enriched_items.append(enriched_item)

                # Track stats
                if categorization.success:
                    successful += 1
                else:
                    failed += 1

                # Progress callback
                items_processed = i + 1
                if progress_callback:
                    await progress_callback(items_processed, total_items)

                # Save checkpoint periodically
                if (i + 1) % checkpoint_interval == 0:
                    self._save_checkpoint(
                        job_id,
                        {"last_index": i, "results": enriched_items},
                        "categorization_checkpoint.json"
                    )

                # Rate limiting (avoid overwhelming AI service)
                if i < total_items - 1:
                    await asyncio.sleep(0.5)

        except Exception as e:
            # Save checkpoint on error
            self._save_checkpoint(
                job_id,
                {"last_index": i, "results": enriched_items, "error": str(e)},
                "categorization_checkpoint.json"
            )
            raise

        # Save final checkpoint
        self._save_checkpoint(
            job_id,
            {
                "last_index": total_items - 1,
                "results": enriched_items,
                "completed": True,
                "stats": {"successful": successful, "failed": failed}
            },
            "categorization_checkpoint.json"
        )

        return enriched_items

    # ======================================================================
    # STAGE 2: PARSING & PREVIEW
    # ======================================================================

    async def parse_to_preview(
        self,
        categorized_items: List[Dict],
        job_id: str,
        skipped_items: Optional[List[Dict]] = None,
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Parse items with AI and create preview data

        Args:
            categorized_items: Items with AI categorization
            job_id: Job ID for preview file
            progress_callback: Optional callback(items_processed, total_items)

        Returns:
            Preview data in ImportPreview format
        """
        import asyncio
        import re
        from ..config.categories_schema import validate_category

        total_items = len(categorized_items)
        parsed_items = []
        sku_map = {}  # Track SKUs to combine duplicates
        failed = 0

        try:
            for i, item_data in enumerate(categorized_items):
                try:
                    # Parse price
                    price_str = item_data.get('price', 'AU$0')
                    price = self._parse_price(price_str)

                    # Use existing AI categorization
                    validated_category = item_data.get('ai_category', 'Other')
                    validated_subcategory = item_data.get('ai_subcategory', 'Miscellaneous')
                    category_confidence = item_data.get('ai_confidence', 'high')
                    tags = item_data.get('ai_tags', [])

                    # Validate category
                    is_valid, validated_category, validated_subcategory = validate_category(
                        validated_category,
                        validated_subcategory
                    )

                    # Use AI to parse item and extract refined title + quantities
                    parsed = self.ai_service.parse_aliexpress_item(
                        title=item_data['title'],
                        attributes=item_data.get('attributes', ''),
                        packages_ordered=item_data.get('quantity', 1)
                    )

                    if not parsed.success:
                        print(f"[{i+1}/{total_items}] ⚠ AI parsing failed: {parsed.error}")

                    # Generate SKU
                    sku = self._generate_sku(item_data)

                    # Check if SKU already exists (combine duplicates)
                    if sku in sku_map:
                        existing = sku_map[sku]
                        existing['quantity'] += item_data.get('quantity', 1)
                        existing['total_units'] += parsed.total_units

                        # Add to purchase history
                        existing['purchase_history'].append({
                            'order_id': item_data.get('orderId'),
                            'order_date': item_data.get('orderDateIso'),
                            'quantity': item_data.get('quantity', 1),
                            'units': parsed.total_units,
                            'price_per_unit': price,
                            'store': item_data.get('storeName')
                        })

                        # Recalculate weighted average
                        total_cost = sum(
                            p['price_per_unit'] * p['quantity']
                            for p in existing['purchase_history']
                        )
                        existing['avg_cost_per_unit'] = total_cost / existing['total_units']

                        # Use earliest order date
                        existing['order_date'] = min(
                            p['order_date']
                            for p in existing['purchase_history']
                            if p.get('order_date')
                        )

                        # Progress callback
                        if progress_callback:
                            await progress_callback(i + 1, total_items)

                        continue

                    # Create parsed item
                    parsed_item = {
                        # Original data
                        "original_title": item_data['title'],
                        "product_id": item_data.get('productId', ''),
                        "attributes": item_data.get('attributes', ''),
                        "price": price,
                        "quantity": item_data.get('quantity', 1),
                        "order_id": item_data.get('orderId'),
                        "order_date": item_data.get('orderDateIso'),
                        "store_name": item_data.get('storeName'),
                        "product_url": item_data.get('productUrl'),
                        "image_url": item_data.get('imageUrl'),

                        # AI-parsed data
                        "title": parsed.refined_title or item_data['title'],
                        "sku": sku,
                        "category": validated_category,
                        "subcategory": validated_subcategory,
                        "category_confidence": category_confidence,
                        "description": parsed.description,
                        "key_specs": parsed.key_specs,
                        "tags": self._normalize_tags(tags),
                        "units_per_package": parsed.units_per_package,
                        "total_units": parsed.total_units,
                        "avg_cost_per_unit": price / parsed.total_units if parsed.total_units > 0 else price,
                        "purchase_history": [{
                            'order_id': item_data.get('orderId'),
                            'order_date': item_data.get('orderDateIso'),
                            'quantity': item_data.get('quantity', 1),
                            'units': parsed.total_units,
                            'price_per_unit': price,
                            'store': item_data.get('storeName')
                        }],

                        # Metadata
                        "parsing_success": parsed.success,
                        "parsing_error": parsed.error,
                        "category_validation": "valid" if is_valid else "fallback",
                        "parsed_at": datetime.now().isoformat()
                    }

                    sku_map[sku] = parsed_item
                    parsed_items.append(parsed_item)

                    # Progress callback
                    if progress_callback:
                        await progress_callback(i + 1, total_items)

                    # Rate limiting
                    if i < total_items - 1:
                        await asyncio.sleep(0.3)  # Faster than Stage 1

                except Exception as e:
                    print(f"\n✗ Failed: {item_data.get('title', 'Unknown')[:60]}")
                    print(f"  Error: {e}")
                    failed += 1
                    continue

        except Exception as e:
            # Save checkpoint on error
            raise

        # Add skipped items to preview (marked as duplicates)
        if skipped_items and len(skipped_items) > 0:
            for raw_item in skipped_items:
                sku = self._generate_sku(raw_item)
                existing_item = self.db.query(Item).filter(Item.sku == sku).first()

                if existing_item:
                    # Parse images if it's a JSON string
                    image_url = None
                    if existing_item.images:
                        images = existing_item.images
                        if isinstance(images, str):
                            try:
                                images = json.loads(images)
                            except:
                                images = None
                        if images and isinstance(images, list) and len(images) > 0:
                            image_url = images[0].get("url")

                    # Convert tags to a safe, serializable format
                    tags_str = ""
                    try:
                        if hasattr(existing_item, "tags") and existing_item.tags:
                            tags_str = ",".join([getattr(tag, "name", "") for tag in existing_item.tags if getattr(tag, "name", "")])
                        else:
                            # Fallback to plain text tags field if present
                            tags_str = getattr(existing_item, "tags_text", "") or getattr(existing_item, "tags", "") or ""
                    except Exception:
                        tags_str = ""

                # Estimate units for this import (fallback to 1 if unknown)
                purchase_units = item_data.get("total_units") or item_data.get("quantity") or 1

                # Convert existing DB item to preview format
                parsed_items.append({
                    "sku": existing_item.sku,
                    "title": existing_item.title,
                    "category": existing_item.ai_category or "Uncategorized",
                    "subcategory": existing_item.ai_subcategory or "",
                    "category_confidence": existing_item.ai_confidence or "high",
                    "image_url": image_url,
                    "total_units": purchase_units or existing_item.quantity_total,
                    "avg_cost_per_unit": existing_item.cost_per_unit,
                    "product_url": existing_item.product_url,
                    "tags": tags_str,
                    "is_duplicate": True,  # Mark as duplicate
                    "existing_item_id": existing_item.id,
                    "purchase_history": [{"units": purchase_units}]
                })

        # Detect suggested new parent categories
        suggested_new_parents = self._detect_new_parent_categories(parsed_items)

        # Create preview data in ImportPreview format
        preview_data = {
            "items": parsed_items,
            "order_info": {
                "source": "aliexpress",
                "total_items": len(parsed_items),
                "failed_items": failed
            },
            "suggested_new_parents": suggested_new_parents,
            "diagnostics": {
                "parsed_at": datetime.now().isoformat(),
                "total_processed": total_items,
                "successful": len(parsed_items) - (len(skipped_items) if skipped_items else 0),
                "failed": failed,
                "duplicates_combined": total_items - len(parsed_items) - failed,
                "duplicates_skipped": len(skipped_items) if skipped_items else 0
            }
        }

        # Save preview file
        preview_path = self._save_checkpoint(job_id, preview_data, "preview.json")

        return preview_data

    # ======================================================================
    # STAGE 3: DATABASE IMPORT
    # ======================================================================

    async def execute_import(
        self,
        preview_data: Dict,
        job_id: str,
        selected_indices: Optional[List[int]] = None,
        inventory_id: int = 1,
        item_inventories: Optional[Dict[int, int]] = None,
        item_categories: Optional[Dict[int, int]] = None,
        progress_callback: Optional[Callable] = None,
        conflict_resolutions: Optional[Dict[int, str]] = None,
        approved_parents: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        Import preview items to database

        Args:
            preview_data: Preview JSON from Stage 2
            job_id: Job ID for tracking
            selected_indices: Optional list of item indices to import (None = all)
            inventory_id: Default inventory ID (fallback)
            item_inventories: Per-item inventory mapping {index: inventory_id}
            item_categories: Per-item category mapping {index: category_id}
            progress_callback: Optional callback(items_processed, total_items)
            conflict_resolutions: Duplicate resolution strategy {index: "skip"|"update"|"create_new"}
            approved_parents: List of approved parent categories to create [{"name": str, "description": str}]

        Returns:
            {
                "success": bool,
                "items_imported": int,
                "items_failed": int,
                "imported_items": List[Dict]
            }
        """
        items = preview_data.get("items", [])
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

        # Filter by selected indices
        if selected_indices is not None:
            items_to_import = [(i, items[i]) for i in selected_indices if i < len(items)]
        else:
            items_to_import = [(i, item) for i, item in enumerate(items)]

        imported_items = []
        failed_items = []

        for original_idx, item_data in items_to_import:
            try:
                # Check if this is a duplicate (already exists in database)
                is_duplicate = item_data.get("is_duplicate", False)
                sku = item_data.get("sku")
                resolution = conflict_resolutions.get(original_idx, "create_new")
                existing_item = None

                if is_duplicate:
                    # Prefer explicit existing_item_id if provided
                    if item_data.get("existing_item_id"):
                        existing_item = self.db.query(Item).filter(Item.id == item_data["existing_item_id"]).first()
                    # Fallback to SKU lookup
                    if not existing_item and sku:
                        existing_item = self.db.query(Item).filter(Item.sku == sku).first()

                    if not existing_item:
                        # SKU/id not found, treat as new item
                        print(f"⚠ Item marked as duplicate but not found. SKU: {sku}, existing_id: {item_data.get('existing_item_id')}")
                        is_duplicate = False
                    elif resolution == "skip":
                        # Skip this duplicate entirely
                        continue
                    elif resolution == "create_new":
                        # Force a new item even though SKU exists
                        sku = f"{sku}-copy-{uuid.uuid4().hex[:6]}" if sku else uuid.uuid4().hex[:8]
                        item_data["sku"] = sku
                        is_duplicate = False
                    else:
                        # resolution == update
                        item = existing_item
                        print(f"📦 Updating existing item: {item.title} (SKU: {item.sku})")

                if not is_duplicate:
                    # Create new item
                    # Get or create category
                    category = self._get_or_create_category(
                        item_data.get("category"),
                        item_data.get("subcategory")
                    )

                    # Build specifications from key_specs
                    specs = item_data.get("key_specs", {})
                    if item_data.get("product_id"):
                        specs["product_id"] = item_data["product_id"]
                    if item_data.get("attributes"):
                        specs["attributes"] = item_data["attributes"]

                    # Build images array
                    images = []
                    if item_data.get("image_url"):
                        images.append({
                            "url": item_data["image_url"],
                            "is_primary": True,
                            "source": "aliexpress"
                        })

                    # Use first order date as purchase date
                    purchase_date = datetime.now()
                    if item_data.get("purchase_history") and len(item_data["purchase_history"]) > 0:
                        try:
                            order_date_str = item_data["purchase_history"][0].get("order_date")
                            if order_date_str:
                                purchase_date = datetime.fromisoformat(order_date_str) if 'T' in order_date_str else datetime.strptime(order_date_str, "%Y-%m-%d")
                        except:
                            pass

                    # Determine inventory for this item (per-item override or default)
                    item_inventory_id = inventory_id
                    if item_inventories and original_idx in item_inventories:
                        item_inventory_id = item_inventories[original_idx]

                    # Create Item record
                    item = Item(
                        title=item_data.get("title", "Untitled"),
                        sku=item_data.get("sku"),
                        quantity_total=item_data.get("total_units", 0),
                        quantity_available=item_data.get("total_units", 0),
                        cost_per_unit=item_data.get("avg_cost_per_unit", 0),
                        currency="AUD",
                        category_id=category.id if category else None,
                        ai_category=item_data.get("category"),
                        ai_subcategory=item_data.get("subcategory"),
                        ai_confidence=item_data.get("category_confidence", "high"),
                        tags_text=item_data.get("tags"),  # Keep for backward compat
                        product_url=item_data.get("product_url"),
                        images=images if images else None,
                        specifications=specs if specs else None,
                        comments=item_data.get("description"),
                        condition="new",
                        inventory_id=item_inventory_id,
                        date_added=purchase_date,
                        created_at=datetime.now()
                    )
                    self.db.add(item)
                    self.db.flush()  # Get item ID

                    # Create/link tags to item
                    tag_list = item_data.get("tags")
                    if tag_list:
                        # Handle both string and list formats
                        if isinstance(tag_list, str):
                            tag_names = [t.strip() for t in tag_list.split(',') if t.strip()]
                        else:
                            tag_names = tag_list

                        for tag_name in tag_names:
                            normalized = self._normalize_tag(tag_name)
                            if not normalized:
                                continue

                            # Get or create Tag
                            tag = self.db.query(Tag).filter(Tag.name == normalized).first()
                            if not tag:
                                tag = Tag(name=normalized, usage_count=0)
                                self.db.add(tag)
                                self.db.flush()

                            # Link to item (avoid duplicates)
                            if tag not in item.tags:
                                item.tags.append(tag)
                                tag.usage_count += 1

                # Create orders and order items from purchase_history
                total_quantity = 0
                for purchase in item_data.get("purchase_history", []):
                    # Create or get order
                    order = self._create_or_get_order({
                        "order_number": purchase.get("order_id"),
                        "supplier": purchase.get("store"),
                        "order_date": purchase.get("order_date"),
                        "currency": "AUD",
                        "source": "aliexpress"
                    }, source="aliexpress")

                    # Create OrderItem link
                    order_item = OrderItem(
                        order_id=order.id,
                        item_id=item.id,
                        quantity_ordered=purchase.get("units", 0),
                        quantity_received=purchase.get("units", 0),
                        price_per_unit=purchase.get("price_per_unit", 0)
                    )
                    self.db.add(order_item)
                    total_quantity += purchase.get("units", 0)

                # Handle quantity update for duplicates
                if is_duplicate:
                    # Update existing item quantities
                    quantity_to_add = 0
                    if item_data.get("purchase_history"):
                        quantity_to_add = sum(p.get("units", 0) for p in item_data["purchase_history"])
                    if not quantity_to_add:
                        quantity_to_add = item_data.get("total_units", 0) or item_data.get("quantity", 0) or 1

                    quantity_before = item.quantity_total

                    item.quantity_total += quantity_to_add
                    item.quantity_available += quantity_to_add

                    # Create transaction for duplicate update (transaction-first pattern)
                    transaction = Transaction(
                        item_id=item.id,
                        transaction_type='add',
                        quantity_change=quantity_to_add,
                        quantity_before=quantity_before,
                        quantity_after=item.quantity_total,
                        reason='Additional purchase - AliExpress bulk import',
                        reference_type='import',
                        notes=f'Job ID: {job_id} | Duplicate item re-imported',
                        created_at=datetime.now()
                    )
                    self.db.add(transaction)
                else:
                    # Create transaction for new item (transaction-first pattern)
                    transaction = Transaction(
                        item_id=item.id,
                        transaction_type='add',
                        quantity_change=item.quantity_total,
                        quantity_before=0,
                        quantity_after=item.quantity_total,
                        reason='Imported from AliExpress bulk import',
                        reference_type='import',
                        notes=f'Job ID: {job_id}',
                        created_at=datetime.now()
                    )
                    self.db.add(transaction)

                self.db.commit()

                imported_items.append({
                    "id": item.id,
                    "title": item.title,
                    "sku": item.sku,
                    "quantity": item.quantity_total
                })

                # Progress callback
                if progress_callback:
                    await progress_callback(idx + 1, len(items_to_import))

            except Exception as e:
                self.db.rollback()
                error_msg = str(e)
                print(f"❌ Failed to import item: {item_data.get('title', 'Unknown')}")
                print(f"   Error: {error_msg}")
                import traceback
                traceback.print_exc()
                failed_items.append({
                    "title": item_data.get("title", "Unknown"),
                    "error": error_msg
                })

        return {
            "success": True,
            "items_imported": len(imported_items),
            "items_failed": len(failed_items),
            "imported_items": imported_items,
            "failed_items": failed_items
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

    def _create_or_get_order(self, order_info: Dict, source: str = "aliexpress") -> Order:
        """Create or get existing order by order_number"""
        order_number = order_info.get("order_number")

        # Fallback: generate a synthetic order number if missing to avoid nulls
        if not order_number:
            order_number = f"{source}-import-{datetime.now().strftime('%Y%m%d%H%M%S')}"

        if order_number:
            # Check if order exists
            existing = self.db.query(Order).filter(Order.order_number == order_number).first()
            if existing:
                return existing

        # Parse order date
        order_date = datetime.now()
        if order_info.get("order_date"):
            try:
                date_str = order_info["order_date"]
                order_date = datetime.fromisoformat(date_str) if 'T' in date_str else datetime.strptime(date_str, "%Y-%m-%d")
            except:
                pass

        # Create new order
        order = Order(
            order_number=order_number,
            source=source,  # Import source (aliexpress, amazon, etc)
            supplier=order_info.get("supplier", "Unknown"),
            order_date=order_date,
            total_cost=0,  # Will be calculated
            currency=order_info.get("currency", "AUD"),
            status=order_info.get("status", "delivered"),  # Most imports are historical/delivered
            created_at=datetime.now()
        )
        self.db.add(order)
        self.db.flush()
        return order

    # ======================================================================
    # FULL PIPELINE ORCHESTRATION
    # ======================================================================

    async def process_full_pipeline(
        self,
        json_file_path: str,
        job_id: str,
        force_reprocess: bool = False,
        enable_write_lock: bool = True
    ):
        """
        Full pipeline orchestration for background task

        1. Load JSON file
        2. Incremental check (filter existing SKUs)
        3. Stage 1: Categorization
        4. Stage 2: Parsing
        5. Save preview file
        6. Update job status to "preview_ready"

        Args:
            json_file_path: Path to uploaded JSON file
            job_id: Job ID for tracking
            force_reprocess: Force re-categorization of existing items
            enable_write_lock: Enable system write-lock during processing
        """
        from ..models.import_job import ImportJob

        # Get job record
        job = self.db.query(ImportJob).filter(ImportJob.job_id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")

        def is_cancelled() -> bool:
            try:
                self.db.refresh(job)
            except Exception:
                return False
            return job.status == "failed" and job.error == "Cancelled by user"

        try:
            # Update status to processing
            job.status = "processing"
            job.current_stage = "loading"
            self.db.commit()

            # 1. Load JSON file
            print(f"Loading JSON file: {json_file_path}")
            with open(json_file_path, 'r', encoding='utf-8') as f:
                json_items = json.load(f)

            total_items = len(json_items)
            print(f"Loaded {total_items} items")

            # 2. Incremental check (filter existing SKUs)
            job.current_stage = "incremental_check"
            self.db.commit()

            check_result = await self.incremental_check(json_items, force_reprocess)
            items_to_process = check_result["items_to_process"]
            items_skipped = check_result["skipped_count"]

            job.items_skipped = items_skipped
            self.db.commit()

            print(f"Incremental check: {len(items_to_process)} to process, {items_skipped} skipped")

            # Abort early if cancelled after incremental check
            if is_cancelled():
                print(f"Job {job_id} cancelled after incremental check.")
                return

            if len(items_to_process) == 0:
                # All items already exist - create preview showing existing items
                job.status = "preview_ready"
                job.current_stage = None
                job.progress_percentage = 100.0
                job.items_processed = total_items
                job.system_locked = False  # Release write lock (all items skipped)

                # Fetch existing items from database to show in preview
                preview_items = []
                for raw_item in check_result.get("items_skipped", []):
                    sku = self._generate_sku(raw_item)
                    existing_item = self.db.query(Item).filter(Item.sku == sku).first()

                    if existing_item:
                        # Parse images if it's a JSON string
                        image_url = None
                        if existing_item.images:
                            images = existing_item.images
                            if isinstance(images, str):
                                try:
                                    images = json.loads(images)
                                except:
                                    images = None
                            if images and isinstance(images, list) and len(images) > 0:
                                image_url = images[0].get("url")

                        # Convert Tag objects to comma-separated string
                        tags_str = ""
                        if existing_item.tags:
                            try:
                                # Handle Tag relationship (list of Tag objects)
                                tags_str = ','.join([tag.name for tag in existing_item.tags])
                            except (AttributeError, TypeError):
                                # Fallback to tags_text if tags relationship fails
                                tags_str = existing_item.tags_text or ""
                        elif existing_item.tags_text:
                            tags_str = existing_item.tags_text

                        # Convert existing DB item to preview format
                        preview_items.append({
                            "sku": existing_item.sku,
                            "title": existing_item.title,
                            "category": existing_item.ai_category or "Uncategorized",
                            "subcategory": existing_item.ai_subcategory or "",
                            "category_confidence": existing_item.ai_confidence or "high",
                            "image_url": image_url,
                            "total_units": existing_item.quantity_total,
                            "avg_cost_per_unit": existing_item.cost_per_unit,
                            "product_url": existing_item.product_url,
                            "tags": tags_str,
                            "is_duplicate": True,  # Mark as duplicate
                            "existing_item_id": existing_item.id
                        })

                preview_data = {
                    "items": preview_items,
                    "order_info": {
                        "source": "aliexpress",
                        "total_items": total_items,
                        "failed_items": 0
                    },
                    "diagnostics": {
                        "parsed_at": datetime.now().isoformat(),
                        "total_processed": 0,
                        "successful": 0,
                        "failed": 0,
                        "duplicates_skipped": items_skipped
                    }
                }

                # Save preview file
                preview_file_rel = f"data/aliexpress_jobs/{job_id}/preview.json"
                preview_file = DATA_DIR.parent / preview_file_rel
                preview_file.parent.mkdir(parents=True, exist_ok=True)
                with open(preview_file, 'w', encoding='utf-8') as f:
                    json.dump(preview_data, f, indent=2, ensure_ascii=False)

                job.preview_file = preview_file_rel
                self.db.commit()
                print(f"All items already exist. Preview generated with {items_skipped} duplicates (lock released).")
                return

            # 3. Stage 1: Categorization
            job.current_stage = "categorization"
            self.db.commit()

            # Progress callback for Stage 1
            async def stage1_progress(processed, total):
                if is_cancelled():
                    raise asyncio.CancelledError("Job cancelled by user")
                job.items_processed = processed + items_skipped  # Include skipped in count
                job.progress_percentage = (processed / len(items_to_process)) * 50  # 0-50%
                self.db.commit()
                print(f"Stage 1: {processed}/{total} ({job.progress_percentage:.1f}%)")

            categorized_items = await self.categorize_batch(
                items=items_to_process,
                job_id=job_id,
                progress_callback=stage1_progress
            )

            print(f"Stage 1 complete: {len(categorized_items)} items categorized")

            # 4. Stage 2: Parsing
            job.current_stage = "parsing"
            self.db.commit()

            # Progress callback for Stage 2
            async def stage2_progress(processed, total):
                if is_cancelled():
                    raise asyncio.CancelledError("Job cancelled by user")
                job.items_processed = processed + items_skipped
                job.progress_percentage = 50 + (processed / len(categorized_items)) * 50  # 50-100%
                self.db.commit()
                print(f"Stage 2: {processed}/{total} ({job.progress_percentage:.1f}%)")

            preview_data = await self.parse_to_preview(
                categorized_items=categorized_items,
                job_id=job_id,
                skipped_items=check_result.get("items_skipped", []),
                progress_callback=stage2_progress
            )

            print(f"Stage 2 complete: {len(preview_data['items'])} items in preview")

            # 5. Save preview file (already saved by parse_to_preview)
            preview_path = self._get_job_directory(job_id) / "preview.json"
            job.preview_file = str(preview_path.relative_to(Path(__file__).parent.parent.parent.parent))

            # 6. Update job status to preview_ready
            job.status = "preview_ready"
            job.current_stage = None
            job.progress_percentage = 100.0
            job.items_processed = total_items
            job.completed_at = datetime.now()
            job.system_locked = False  # Release write lock on success
            self.db.commit()

            print(f"✓ Full pipeline complete! Job {job_id} ready for preview.")

        except Exception as e:
            # Update job with error and release lock
            job.status = "failed"
            job.error = str(e)
            job.completed_at = datetime.now()
            job.system_locked = False  # CRITICAL: Always release write lock on failure
            self.db.commit()
            print(f"✗ Pipeline failed: {e}")
            raise

        finally:
            # Failsafe: Ensure lock is always released
            if job.system_locked and job.status in ["preview_ready", "failed", "completed"]:
                job.system_locked = False
                self.db.commit()
                print(f"⚠️ Failsafe: Released orphaned lock for job {job_id}")

    # ======================================================================
    # HELPER METHODS
    # ======================================================================

    def _generate_sku(self, item: Dict) -> str:
        """
        Generate SKU from AliExpress item
        SKU = productId + attributes (sanitized)

        Example: "1005009788235620-Color--TC2030-IDC-NL-10"
        """
        product_id = item.get("productId", "")
        attributes = item.get("attributes", "")

        # Sanitize attributes: remove spaces, commas, colons
        sanitized = attributes.replace(" ", "-").replace(",", "").replace(":", "-")

        if sanitized:
            return f"{product_id}-{sanitized}"
        else:
            return product_id

    def _parse_price(self, price_str: str) -> float:
        """Parse various price formats: 'AU$31.79', 'US $4.89', '$5.00' to float"""
        if not price_str:
            return 0.0
        import re
        match = re.search(r'[\d.]+', str(price_str))
        return float(match.group()) if match else 0.0

    def _normalize_tags(self, tags: List[str]) -> str:
        """
        Normalize tags to comma-separated lowercase string

        Example: ["USB-C", "3.3V", "Module"] -> "usb-c,3-3v,module"
        """
        if not tags:
            return ""

        normalized = []
        for tag in tags:
            # Lowercase, replace spaces with hyphens
            tag = tag.lower().replace(" ", "-")
            # Remove special chars except hyphens
            tag = "".join(c if c.isalnum() or c == "-" else "" for c in tag)
            if tag:
                normalized.append(tag)

        return ",".join(normalized)

    def _normalize_tag(self, tag: str) -> str:
        """Normalize single tag name (lowercase, hyphenated, no special chars)"""
        import re
        tag = tag.lower().strip()
        tag = re.sub(r'[^\w\s-]', '', tag)
        tag = re.sub(r'[\s_]+', '-', tag)
        return tag

    def _detect_new_parent_categories(self, parsed_items: List[Dict]) -> List[Dict[str, Any]]:
        """
        Detect which parent categories from parsed items don't exist in database yet

        Args:
            parsed_items: List of parsed items with category/subcategory

        Returns:
            List of suggested new parents with {name, description, items_count}
        """
        from ..models.category import Category
        from ..config.categories_schema import PARENT_CATEGORIES

        # Collect all unique parent categories from items
        parent_categories = {}
        for item in parsed_items:
            parent_name = item.get("category", "")
            if parent_name and parent_name not in parent_categories:
                parent_categories[parent_name] = 0
            if parent_name:
                parent_categories[parent_name] += 1

        print(f"[DEBUG AliExpress] Parent categories found: {list(parent_categories.keys())}")

        # Check which ones don't exist in database
        suggested_parents = []
        for parent_name, items_count in parent_categories.items():
            # Check if parent exists in database
            existing = self.db.query(Category).filter(
                Category.name == parent_name,
                Category.parent_id.is_(None)
            ).first()

            print(f"[DEBUG AliExpress] Checking parent '{parent_name}': exists={existing is not None}")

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
                print(f"[DEBUG AliExpress] Added '{parent_name}' to suggested parents")

        print(f"[DEBUG AliExpress] Total suggested new parents: {len(suggested_parents)}")
        return suggested_parents

    def _get_job_directory(self, job_id: str) -> Path:
        """Get directory for job files (checkpoints, previews)"""
        from ..database import DATA_DIR
        job_dir = DATA_DIR / "aliexpress_jobs" / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        return job_dir

    def _save_checkpoint(self, job_id: str, data: Dict, checkpoint_name: str = "checkpoint.json"):
        """Save checkpoint file"""
        job_dir = self._get_job_directory(job_id)
        checkpoint_path = job_dir / checkpoint_name

        with open(checkpoint_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        return str(checkpoint_path.relative_to(Path(__file__).parent.parent.parent.parent))

    def _load_checkpoint(self, job_id: str, checkpoint_name: str = "checkpoint.json") -> Optional[Dict]:
        """Load checkpoint file if exists"""
        job_dir = self._get_job_directory(job_id)
        checkpoint_path = job_dir / checkpoint_name

        if not checkpoint_path.exists():
            return None

        with open(checkpoint_path, 'r', encoding='utf-8') as f:
            return json.load(f)
