"""
Import Service - Parse, Preview, and Execute imports
Handles duplicate detection and data transformation
"""
import json
import re
import logging
from difflib import SequenceMatcher
from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass
from sqlalchemy.orm import Session
from dateutil import parser as date_parser

from .ai_service import AIService, ParsedOrder
from ..models import Item, Category, Order, OrderItem, Transaction, Location, Tag
from ..utils.import_logger import ImportLogger

logger = logging.getLogger(__name__)


@dataclass
class DuplicateMatch:
    """Detected duplicate item"""
    existing_item_id: int
    existing_sku: str
    existing_title: str
    match_confidence: str  # exact, high, medium, low
    match_reason: str


@dataclass
class ImportPreviewItem:
    """Preview of item to be imported"""
    title: str
    sku: Optional[str]
    quantity: int
    price_per_unit: float
    category: str
    subcategory: str
    attributes: Optional[str]
    tags: List[str]
    suggested_location: Optional[str]
    order_id: Optional[str] = None
    supplier: Optional[str] = None
    product_url: Optional[str] = None
    image_url: Optional[str] = None
    product_id: Optional[str] = None
    order_date: Optional[str] = None
    duplicate: Optional[DuplicateMatch] = None
    will_import: bool = True  # User can toggle this


@dataclass
class ImportPreview:
    """Preview of entire import before execution"""
    order_info: Dict[str, Any]
    items: List[ImportPreviewItem]
    total_items: int
    duplicate_count: int
    new_items_count: int
    success: bool
    error: Optional[str] = None
    error_type: Optional[str] = None
    diagnostics: Optional[Dict[str, Any]] = None
    suggested_new_parents: Optional[List[Dict[str, Any]]] = None


class ImportService:
    """Service for importing items from parsed order data"""

    def __init__(self, db: Session):
        self.db = db
        self.ai_service = AIService(db)

    def _try_parse_json(self, text: str) -> Optional[List[Dict[str, Any]]]:
        """
        Try to parse input as JSON array (e.g., from AliExpress extension)
        Returns list of items if successful, None if not JSON
        """
        try:
            # Try to clean up common JSON issues
            text_clean = text.strip()

            # Auto-fix: If text starts with { but not [, wrap in array brackets
            if text_clean.startswith('{') and not text_clean.startswith('['):
                print("⚠ Auto-fixing JSON: wrapping comma-separated objects in array brackets")
                text_clean = '[' + text_clean + ']'

            # Try parsing as-is
            data = json.loads(text_clean)

            # Check if it's a list of dicts (array of items)
            if isinstance(data, list) and len(data) > 0:
                if all(isinstance(item, dict) for item in data):
                    print(f"✓ JSON detected: {len(data)} items, first item keys: {list(data[0].keys())[:5]}")
                    return data

            # Check if it's a single dict wrapped (unwrap it)
            if isinstance(data, dict):
                # Look for common wrapper keys
                for key in ['items', 'data', 'results', 'orders']:
                    if key in data and isinstance(data[key], list):
                        items = data[key]
                        if all(isinstance(item, dict) for item in items):
                            print(f"✓ JSON detected (unwrapped from '{key}'): {len(items)} items")
                            return items

            print(f"✗ JSON parse succeeded but format not recognized. Type: {type(data)}")
            return None

        except (json.JSONDecodeError, ValueError) as e:
            print(f"✗ Not valid JSON: {str(e)[:100]}")
            return None
    def _parse_json_items(self, json_items: List[Dict[str, Any]], source: str) -> ImportPreview:
        """
        Parse structured JSON items (e.g., from AliExpress extension)
        - Maps fields directly
        - Uses AI only for categorization
        - Supports multi-order batches by NOT forcing top-level order_info to the first item
        - Extracts quantity robustly (packages ordered × units-per-package when detectable)
        - Computes price_per_unit as per-unit when quantity > 0
        """
        def _safe_int(v, default: int = 0) -> int:
            try:
                return int(v)
            except Exception:
                return default

        def _parse_price(price_str: Any) -> float:
            """
            Parse strings like "AU$2.54", "$12.00", "2.54", etc.
            """
            if price_str is None:
                return 0.0
            if isinstance(price_str, (int, float)):
                return float(price_str)

            s = str(price_str).strip()
            if not s:
                return 0.0

        # Remove currency markers / letters, keep digits, dot, comma, minus
        # e.g. "AU$2.54" -> "2.54"
            s = re.sub(r"[^\d\.,\-]", "", s)

        # If comma used as thousands separator, drop commas
        # If comma used as decimal separator (rare in AU), this might misparse,
        # but AliExpress AU typically uses '.' decimals.
            s = s.replace(",", "")

            try:
                return float(s)
            except Exception:
                return 0.0

        def _extract_units_per_package(attributes: str, title: str) -> int:
            """
            Try to detect how many units are in ONE package.
            We search attributes first (more reliable), then title.

            Examples:
            - "Package Quantity: 10PCS" -> 10
            - "Diameter: 50 Pieces M2.5" -> 50
            - "420pcs 1set" -> 420 (prefer pcs count)
            - "5pcs" -> 5
            """
            haystacks = []
            if attributes:
                haystacks.append(attributes)
            if title:
                haystacks.append(title)

        # Prefer explicit "Package Quantity: N" style
                for h in haystacks:
                    m = re.search(r"package\s*quantity\s*:\s*(\d+)", h, re.IGNORECASE)
                    if m:
                        return _safe_int(m.group(1), 1)

        # General pcs/pieces/sets patterns
            patterns = [
                r"(\d+)\s*(?:pcs|pc|pieces|piece)\b",
                r"(\d+)\s*(?:sets?|set)\b",
            ]
            for h in haystacks:
                for pat in patterns:
                    m = re.search(pat, h, re.IGNORECASE)
                    if m:
                        return _safe_int(m.group(1), 1)

            return 1

        def _normalize_tags(tags: List[str]) -> List[str]:
            """Normalize AI tags to consistent format: lowercase, hyphens, no special chars"""
            normalized = []
            for tag in tags:
                # lowercase, replace : and spaces with -, strip non-alphanumeric except hyphen
                t = tag.lower().replace(":", "-").replace(" ", "-")
                t = re.sub(r'[^a-z0-9-]', '', t)
                t = re.sub(r'-+', '-', t).strip('-')  # collapse repeated hyphens, trim edges
                if t:
                    normalized.append(t)
            return normalized

        preview_items: List[ImportPreviewItem] = []
        duplicate_count = 0

    # Detect multi-order batch up front (for correct preview metadata)
        order_ids = [i.get("orderId") for i in json_items if i.get("orderId")]
        unique_order_ids = sorted(set(order_ids))
        is_multi_order = len(unique_order_ids) > 1

    # Optional: count items per order for diagnostics
        per_order_counts: Dict[str, int] = {}
        for oid in order_ids:
            per_order_counts[oid] = per_order_counts.get(oid, 0) + 1

        for json_item in json_items:
            title = json_item.get("title", "Unknown Item")
            attributes = json_item.get("attributes", "") or ""

        # Packages ordered is the explicit quantity field from the JSON
            packages_ordered = _safe_int(json_item.get("quantity", 1), 1)
            if packages_ordered <= 0:
                packages_ordered = 1

        # Units per package from attributes/title
            units_per_package = _extract_units_per_package(attributes, title)
            if units_per_package <= 0:
                units_per_package = 1

        # Total units stored in inventory
            quantity_total_units = packages_ordered * units_per_package

        # Price: assume json_item["price"] is line total for the ordered packages (typical)
            line_total_price = _parse_price(json_item.get("price", 0.0))

        # Compute true per-unit price (line total / total units)
            price_per_unit = 0.0
            if quantity_total_units > 0:
                price_per_unit = round(line_total_price / float(quantity_total_units), 6)

        # SKU preference: skuId (variant) > productId
            sku = json_item.get("skuId") or json_item.get("productId")

        # Extract order date (prefer ISO format)
            order_id = json_item.get("orderId")
            order_date = json_item.get("orderDateIso") or json_item.get("orderDate")

        # AI categorization only
            categorization = self.ai_service.categorize_item(title, attributes)

        # Normalize tags for consistency
            normalized_tags = _normalize_tags(categorization.tags)

            duplicate = self._detect_duplicate(
                title,
                sku,
                attributes,
                order_id=order_id
            )

            preview_item = ImportPreviewItem(
                title=title,
                sku=sku,
                quantity=quantity_total_units,
                price_per_unit=price_per_unit,
                category=categorization.category,
                subcategory=categorization.subcategory,
                attributes=attributes,
                tags=normalized_tags,
                suggested_location=None,
                order_id=json_item.get("orderId"),
                supplier=json_item.get("storeName"),
                product_url=json_item.get("productUrl"),
                image_url=json_item.get("imageUrl"),
                product_id=json_item.get("productId"),
                order_date=order_date,
                duplicate=duplicate,
                will_import=True
            )

            if preview_item.duplicate:
                duplicate_count += 1
                preview_item.will_import = False
    
            preview_items.append(preview_item)

    # Build order info:
    # - If single order, keep the existing behaviour (use first item).
    # - If multi-order, don't lie: mark as multi and let per-item order_id drive create/import.
        first_item = json_items[0] if json_items else {}
        if not is_multi_order:
            order_info = {
                "order_number": first_item.get("orderId"),
                "order_date": first_item.get("orderDateIso") or first_item.get("orderDate"),
                "supplier": first_item.get("storeName"),
                "currency": first_item.get("currency", "AUD"),
                "source": source,
            }
        else:
            # For preview purposes; actual import uses per-item order_id/supplier
            order_info = {
                "order_number": "multi",
                "order_date": None,
                "supplier": None,
                "currency": first_item.get("currency", "AUD"),
                "source": source,
            }

        return ImportPreview(
            order_info=order_info,
            items=preview_items,
            total_items=len(preview_items),
            duplicate_count=duplicate_count,
            new_items_count=len(preview_items) - duplicate_count,
            success=True,
            diagnostics={
                "model": "json-direct-parse",
                "method": "Direct JSON field mapping with AI categorization",
                "items_count": len(json_items),
                "multi_order": is_multi_order,
                "unique_order_ids": unique_order_ids,
                "per_order_counts": per_order_counts,
                # pricing/qty behaviour notes (helps when debugging)
                "quantity_rule": "quantity_total_units = packages_ordered × units_per_package (attributes/title)",
                "price_rule": "price_per_unit = line_total_price / quantity_total_units",
            },
        )

    def parse_and_preview(self, text: str, source: str = "manual") -> ImportPreview:
        """
        Parse pasted text and generate import preview with duplicate detection

        Args:
            text: Raw pasted order text
            source: Source identifier (email, pdf, manual, etc.)

        Returns:
            ImportPreview with items and duplicate detection
        """
        # Try parsing as JSON first (for AliExpress extension data)
        json_items = self._try_parse_json(text)
        if json_items:
            return self._parse_json_items(json_items, source)

        # Parse with AI for unstructured text
        parsed = self.ai_service.parse_order_text(text, source)

        if not parsed.success:
            return ImportPreview(
                order_info={},
                items=[],
                total_items=0,
                duplicate_count=0,
                new_items_count=0,
                success=False,
                error=parsed.error,
                error_type=parsed.error_type,
                diagnostics=parsed.diagnostics
            )

        # Convert to preview items with duplicate detection
        preview_items = []
        duplicate_count = 0

        for item_data in parsed.items:
            # Check for duplicates
            duplicate = self._detect_duplicate(
                title=item_data.get("title", ""),
                sku=item_data.get("sku"),
                attributes=item_data.get("attributes", ""),
                order_id=item_data.get("order_id")
            )

            if duplicate:
                duplicate_count += 1

            # Get category info
            ai_cat = item_data.get("ai_categorization", {})

            preview_item = ImportPreviewItem(
                title=item_data.get("title", ""),
                sku=item_data.get("sku"),
                quantity=item_data.get("quantity", 1),
                price_per_unit=item_data.get("price_per_unit", 0.0),
                category=ai_cat.get("category", "Uncategorized"),
                subcategory=ai_cat.get("subcategory", "Unknown"),
                attributes=item_data.get("attributes"),
                tags=ai_cat.get("tags", []),
                suggested_location=ai_cat.get("suggested_location"),
                order_id=item_data.get("order_id"),
                supplier=item_data.get("supplier"),
                product_url=item_data.get("product_url"),
                image_url=item_data.get("image_url"),
                product_id=item_data.get("product_id"),
                duplicate=duplicate,
                will_import=(duplicate is None)
            )
            preview_items.append(preview_item)

        # Detect suggested new parent categories
        suggested_new_parents = self._detect_new_parent_categories(preview_items)
        print(f"[DEBUG] Suggested new parents: {suggested_new_parents}")

        return ImportPreview(
            order_info=parsed.order,
            items=preview_items,
            total_items=len(preview_items),
            duplicate_count=duplicate_count,
            new_items_count=len(preview_items) - duplicate_count,
            suggested_new_parents=suggested_new_parents,
            success=True,
            diagnostics=parsed.diagnostics
        )

    def execute_import(
        self,
        preview: ImportPreview,
        items_to_import: Optional[List[int]] = None,
        conflict_resolutions: Optional[Dict[int, str]] = None,
        logger: Optional[ImportLogger] = None,
        inventory_id: Optional[int] = None,
        item_inventories: Optional[Dict[int, int]] = None,
        approved_parents: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        Execute import of approved items

        Args:
            preview: ImportPreview from parse_and_preview()
            items_to_import: Optional list of item indices to import (None = import all non-duplicates)
            conflict_resolutions: Dict of {item_index: "skip"|"update"|"create_new"} for duplicates
            logger: Optional ImportLogger for tracking
            inventory_id: Optional inventory ID to assign imported items to (default if no per-item assignment)
            item_inventories: Optional dict of {item_index: inventory_id} for per-item inventory assignment

        Returns:
            Dict with import results
        """
        if items_to_import is None:
            # Import all items marked will_import=True
            items_to_import = [i for i, item in enumerate(preview.items) if item.will_import]

        if conflict_resolutions is None:
            conflict_resolutions = {}

        # Log execution start
        if logger:
            logger.log_stage("execute_import_start", {
                "items_to_import_count": len(items_to_import),
                "order_info": preview.order_info
            })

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

            for parent_data in unique_parents:
                # Check if it doesn't already exist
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
                    logger_msg = f"Created approved parent category: {parent_data['name']}"
                    logger.info(logger_msg) if hasattr(logger, 'info') else print(logger_msg)

            self.db.flush()  # Flush to get IDs but don't commit yet

        # Create order if order info exists (for single-order imports)
        # Note: For multi-order imports, orders are created per-item below
        default_order = None
        if preview.order_info.get("order_number"):
            default_order = self._create_or_get_order(preview.order_info, logger)

        # Import each item
        imported_items = []
        failed_items = []

        for idx in items_to_import:
            if idx >= len(preview.items):
                continue

            preview_item = preview.items[idx]

            try:
                # Determine which order this item belongs to
                order = None
                if preview_item.order_id and preview_item.supplier:
                    # Item has its own order info (multi-order import)
                    item_order_info = {
                        "order_number": preview_item.order_id,
                        "supplier": preview_item.supplier,
                        "order_date": preview_item.order_date,
                        "currency": preview.order_info.get("currency", "AUD"),
                        "source": preview.order_info.get("source", "manual")
                    }
                    order = self._create_or_get_order(item_order_info, logger)
                elif default_order:
                    # Use the default order from top-level order_info
                    order = default_order

                # Handle conflict resolution for duplicates
                resolution = conflict_resolutions.get(idx, "create_new")

                if preview_item.duplicate and resolution == "skip":
                    # Skip this item
                    continue

                if preview_item.duplicate and resolution == "update":
                    # Update existing item
                    existing_item = self.db.query(Item).filter(
                        Item.id == preview_item.duplicate.existing_item_id
                    ).first()

                    if existing_item:
                        # Save quantity before update
                        qty_before = existing_item.quantity_available
                        
                        # Add to quantity
                        existing_item.quantity_total += preview_item.quantity
                        existing_item.quantity_available += preview_item.quantity
                        existing_item.last_purchase_price = preview_item.price_per_unit
                        existing_item.updated_at = datetime.now()

                        # Link to order if exists
                        if order:
                            order_item = OrderItem(
                                order_id=order.id,
                                item_id=existing_item.id,
                                quantity_ordered=preview_item.quantity,
                                quantity_received=preview_item.quantity,
                                price_per_unit=preview_item.price_per_unit
                            )
                            self.db.add(order_item)

                        # Create transaction for the update
                        transaction = Transaction(
                            item_id=existing_item.id,
                            transaction_type='add',
                            quantity_change=preview_item.quantity,
                            quantity_before=qty_before,
                            quantity_after=existing_item.quantity_available,
                            reason=f'Updated from {preview.order_info.get("source", "manual")} import',
                            reference_id=order.id if order else None,
                            reference_type='order' if order else None,
                            created_at=datetime.now()
                        )
                        self.db.add(transaction)
                        self.db.commit()

                        imported_items.append({
                            "id": existing_item.id,
                            "title": existing_item.title,
                            "sku": existing_item.sku
                        })
                        continue

                # Get or create category
                category = self._get_or_create_category(
                    preview_item.category,
                    preview_item.subcategory
                )

                # Generate unique SKU if needed
                sku = preview_item.sku
                if not sku:
                    # Generate SKU from title and timestamp
                    base_sku = preview_item.title[:20].upper().replace(" ", "-")
                    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
                    sku = f"{base_sku}-{timestamp}"
                elif preview_item.duplicate and resolution == "create_new":
                    # Append timestamp to create new item with unique SKU
                    timestamp = datetime.now().strftime("%H%M%S")
                    sku = f"{sku}-{timestamp}"

                # Use order date if available, otherwise current date
                purchase_date = order.order_date if order else datetime.now()

                # Build specifications with order info and metadata
                specs = {"attributes": preview_item.attributes or ""}
                if order:
                    specs.update({
                        "order_number": order.order_number,
                        "supplier": order.supplier,
                        "order_date": order.order_date.isoformat() if order.order_date else None,
                        "order_total": order.total_cost
                    })
                # Add product_id if available
                if preview_item.product_id:
                    specs["product_id"] = preview_item.product_id

                # Build images array from image_url
                images = []
                if preview_item.image_url:
                    images.append({
                        "url": preview_item.image_url,
                        "is_primary": True,
                        "source": "import"
                    })

                # Determine inventory for this item (per-item override or default)
                item_inventory_id = item_inventories.get(idx, inventory_id) if item_inventories else inventory_id

                # Create item with inventory assignment
                item = Item(
                    title=preview_item.title,
                    sku=sku,
                    quantity_total=preview_item.quantity,
                    quantity_available=preview_item.quantity,
                    cost_per_unit=preview_item.price_per_unit,
                    currency=preview.order_info.get("currency", "AUD"),
                    category_id=category.id if category else None,
                    ai_category=preview_item.category,
                    ai_subcategory=preview_item.subcategory,
                    ai_confidence="high",
                    tags_text=','.join(preview_item.tags) if preview_item.tags else None,  # Keep for backward compat
                    product_url=preview_item.product_url,
                    images=images if images else None,
                    specifications=specs,
                    condition="new",
                    inventory_id=item_inventory_id,
                    date_added=purchase_date,  # Use order date instead of now
                    created_at=datetime.now()
                )
                self.db.add(item)
                self.db.flush()  # Get item ID

                # Create/link tags to item
                if preview_item.tags:
                    for tag_name in preview_item.tags:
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

                # Log item creation details
                if logger:
                    logger.log_stage(f"item_created_{item.id}", {
                        "id": item.id,
                        "title": item.title,
                        "sku": item.sku,
                        "quantity": item.quantity_total,
                        "tags": preview_item.tags,
                        "category": f"{preview_item.category} > {preview_item.subcategory}",
                        "inventory_id": inventory_id
                    })

                # Link to order if exists
                if order:
                    order_item = OrderItem(
                        order_id=order.id,
                        item_id=item.id,
                        quantity_ordered=preview_item.quantity,
                        quantity_received=preview_item.quantity,
                        price_per_unit=preview_item.price_per_unit
                    )
                    self.db.add(order_item)

                # Create transaction
                transaction = Transaction(
                    item_id=item.id,
                    transaction_type='add',
                    quantity_change=preview_item.quantity,
                    quantity_before=0,
                    quantity_after=preview_item.quantity,
                    reason=f'Imported from {preview.order_info.get("source", "manual")} input',
                    reference_id=order.id if order else None,
                    reference_type='order' if order else None,
                    created_at=datetime.now()
                )
                self.db.add(transaction)

                self.db.commit()
                imported_items.append({
                    "id": item.id,
                    "title": item.title,
                    "sku": item.sku
                })

            except Exception as e:
                self.db.rollback()
                logger.error(f"Failed to import item '{preview_item.title}': {str(e)}")
                failed_items.append({
                    "title": preview_item.title,
                    "error": str(e)
                })

        return {
            "success": True,
            "imported_count": len(imported_items),
            "failed_count": len(failed_items),
            "imported_items": imported_items,
            "failed_items": failed_items,
            "order_id": default_order.id if default_order else None
        }

    def _detect_duplicate(
        self,
        title: str,
        sku: Optional[str],
        attributes: str,
        order_id: Optional[str] = None
    ) -> Optional[DuplicateMatch]:
        """
        Detect if item already exists in database

        Args:
            title: Item title
            sku: Item SKU (if available)
            attributes: Item attributes/variant info

        Returns:
            DuplicateMatch if found, None otherwise
        """
        # First check exact SKU match
        if sku:
            existing = self.db.query(Item).filter(Item.sku == sku).first()
            if existing:
                return DuplicateMatch(
                    existing_item_id=existing.id,
                    existing_sku=existing.sku,
                    existing_title=existing.title,
                    match_confidence="exact",
                    match_reason="Exact SKU match"
                )

        # Check for very similar titles (exact match)
        existing = self.db.query(Item).filter(Item.title == title).first()
        if existing:
            return DuplicateMatch(
                existing_item_id=existing.id,
                existing_sku=existing.sku or "",
                existing_title=existing.title,
                match_confidence="high",
                match_reason="Exact title match"
            )

        def _normalize_title(value: str) -> str:
            value = value.lower()
            value = re.sub(r"[^a-z0-9]+", " ", value)
            return re.sub(r"\s+", " ", value).strip()

        # If order already exists, try to match against items in that order.
        if order_id:
            order = self.db.query(Order).filter(Order.order_number == order_id).first()
            if order:
                order_items = (
                    self.db.query(Item)
                    .join(OrderItem, OrderItem.item_id == Item.id)
                    .filter(OrderItem.order_id == order.id)
                    .all()
                )

                if sku:
                    for candidate in order_items:
                        if candidate.sku == sku:
                            return DuplicateMatch(
                                existing_item_id=candidate.id,
                                existing_sku=candidate.sku or "",
                                existing_title=candidate.title,
                                match_confidence="exact",
                                match_reason="Order re-import (SKU match)"
                            )

                normalized_title = _normalize_title(title)
                if normalized_title:
                    best_match = None
                    best_score = 0.0
                    for candidate in order_items:
                        candidate_title = _normalize_title(candidate.title or "")
                        if not candidate_title:
                            continue
                        if candidate_title == normalized_title:
                            return DuplicateMatch(
                                existing_item_id=candidate.id,
                                existing_sku=candidate.sku or "",
                                existing_title=candidate.title,
                                match_confidence="high",
                                match_reason="Order re-import (title match)"
                            )
                        score = SequenceMatcher(None, normalized_title, candidate_title).ratio()
                        if score > best_score:
                            best_score = score
                            best_match = candidate

                    if best_match and best_score >= 0.88:
                        return DuplicateMatch(
                            existing_item_id=best_match.id,
                            existing_sku=best_match.sku or "",
                            existing_title=best_match.title,
                            match_confidence="medium",
                            match_reason="Order re-import (title similarity)"
                        )

        # For missing SKUs, attempt a normalized title similarity check.
        if not sku and title:
            normalized_title = _normalize_title(title)
            tokens = [t for t in normalized_title.split() if len(t) > 2]
            if tokens:
                candidates_query = self.db.query(Item)
                for token in tokens[:2]:
                    candidates_query = candidates_query.filter(Item.title.ilike(f"%{token}%"))

                candidates = candidates_query.limit(50).all()
                best_match = None
                best_score = 0.0

                for candidate in candidates:
                    candidate_title = _normalize_title(candidate.title or "")
                    if not candidate_title:
                        continue
                    score = SequenceMatcher(None, normalized_title, candidate_title).ratio()
                    if score > best_score:
                        best_score = score
                        best_match = candidate

                if best_match and best_score >= 0.88:
                    return DuplicateMatch(
                        existing_item_id=best_match.id,
                        existing_sku=best_match.sku or "",
                        existing_title=best_match.title,
                        match_confidence="medium",
                        match_reason="Near title match (no SKU)"
                    )

        return None

    def _detect_new_parent_categories(self, preview_items: List[ImportPreviewItem]) -> List[Dict[str, Any]]:
        """
        Detect which parent categories from preview items don't exist in database yet

        Args:
            preview_items: List of preview items with category/subcategory

        Returns:
            List of suggested new parents with {name, description, items_count}
        """
        from ..models.category import Category
        from ..config.categories_schema import PARENT_CATEGORIES
        import logging
        logger = logging.getLogger(__name__)

        # Collect all unique parent categories from items
        parent_categories = {}
        for item in preview_items:
            parent_name = item.category
            if parent_name not in parent_categories:
                parent_categories[parent_name] = 0
            parent_categories[parent_name] += 1

        print(f"[DEBUG] Parent categories found in preview items: {list(parent_categories.keys())}")
        logger.info(f"Parent categories found in preview items: {list(parent_categories.keys())}")

        # Check which ones don't exist in database
        suggested_parents = []
        for parent_name, items_count in parent_categories.items():
            # Check if parent exists in database
            existing = self.db.query(Category).filter(
                Category.name == parent_name,
                Category.parent_id.is_(None)
            ).first()

            print(f"[DEBUG] Checking parent '{parent_name}': exists={existing is not None}, id={existing.id if existing else None}")
            logger.info(f"Checking parent '{parent_name}': exists={existing is not None}")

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
                print(f"[DEBUG] Added '{parent_name}' to suggested parents")
                logger.info(f"Added '{parent_name}' to suggested parents")

        print(f"[DEBUG] Total suggested new parents: {len(suggested_parents)}")
        logger.info(f"Total suggested new parents: {len(suggested_parents)}")
        return suggested_parents

    def _get_or_create_category(
        self,
        category_name: str,
        subcategory_name: str
    ) -> Optional[Category]:
        """
        Get or create category hierarchy using dynamic categorization (Sprint 12)

        Uses CategoryService for:
        - Fuzzy matching to reuse similar subcategories
        - Parent/child hierarchy instead of flat names
        - Name normalization for consistency
        """
        if not category_name:
            return None

        # Use CategoryService for smart category management
        from .category_service import CategoryService
        cat_service = CategoryService(self.db)

        # Get or create subcategory with deduplication
        category, was_created = cat_service.get_or_create_subcategory(
            parent_category_name=category_name,
            subcategory_name=subcategory_name
        )

        if was_created:
            logger.info(f"Created new subcategory: {category_name} > {subcategory_name}")
        else:
            logger.debug(f"Reused existing category: {cat_service.get_full_category_path(category)}")

        return category

    def _create_or_get_order(self, order_info: Dict[str, Any], logger: Optional[ImportLogger] = None) -> Optional[Order]:
        """Create or get existing order with enhanced date parsing"""
        order_number = order_info.get("order_number")
        if not order_number:
            return None

        # Check if order exists
        existing = self.db.query(Order).filter(Order.order_number == order_number).first()
        if existing:
            return existing

        # Parse order date with multiple methods
        order_date = None
        raw_date = order_info.get("order_date")
        
        if raw_date:
            # Try ISO format first
            try:
                order_date = datetime.fromisoformat(raw_date)
                if logger:
                    logger.log_date_parsing(raw_date, order_date, "fromisoformat", True)
            except Exception as e1:
                # Try dateutil parser for flexible parsing
                try:
                    order_date = date_parser.parse(raw_date)
                    if logger:
                        logger.log_date_parsing(raw_date, order_date, "dateutil.parser", True)
                except Exception as e2:
                    # Last resort: default to now but log warning
                    if logger:
                        logger.log_warning(f"Date parsing failed for '{raw_date}'", {
                            "iso_error": str(e1),
                            "dateutil_error": str(e2),
                            "defaulting_to": "current_date"
                        })
                        logger.log_date_parsing(raw_date, None, "failed", False)
                    order_date = datetime.now()

        # Create new order
        order = Order(
            order_number=order_number,
            source=order_info.get("source", "manual"),
            supplier=order_info.get("supplier"),
            order_date=order_date or datetime.now(),
            total_cost=order_info.get("total_cost", 0.0),
            currency=order_info.get("currency", "AUD"),
            status=order_info.get("status", "delivered"),
            source_file_path=order_info.get("source_file_path"),
            created_at=datetime.now()
        )
        self.db.add(order)
        self.db.flush()

        return order

    def _normalize_tag(self, tag: str) -> str:
        """Normalize tag name (lowercase, hyphenated, no special chars)"""
        tag = tag.lower().strip()
        tag = re.sub(r'[^\w\s-]', '', tag)
        tag = re.sub(r'[\s_]+', '-', tag)
        return tag
