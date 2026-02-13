"""
Agent Service - Business logic for MCP/Agent API

Implements 28 tools across 6 categories:
1. Search & Discovery (6 tools)
2. Stock Operations (4 tools)
3. Usage Tracking (4 tools)
4. Import Operations (3 tools)
5. Analysis & Reporting (3 tools)
6. Admin Operations (3 tools)

Used by both REST API and MCP server.
"""
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, func, desc
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import json
import re
from ..constants import SIMILARITY_THRESHOLD_DEFAULT

from ..models import (
    Item, Category, Location, Inventory, Transaction, Order, OrderItem
)
from .stock_service import StockService
from .import_service import ImportService


@dataclass
class AgentResponse:
    """Standardized response for all agent operations"""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    error_type: Optional[str] = None
    warnings: Optional[List[Dict[str, str]]] = None

    def to_dict(self):
        return asdict(self)


class AgentService:
    """Service for agent/MCP operations"""

    def __init__(self, db: Session):
        self.db = db
        self.stock_service = StockService(db)
        self.import_service = ImportService(db)

    # ========================================
    # 1. SEARCH & DISCOVERY (6 tools)
    # ========================================

    def search_items(
        self,
        query: str,
        category_id: Optional[int] = None,
        location_id: Optional[int] = None,
        inventory_id: Optional[int] = None,
        limit: int = 20
    ) -> AgentResponse:
        """Search items by keyword with filters

        Returns: List of matching items with stock levels
        """
        try:
            # Base query - exclude deleted items
            q = self.db.query(Item).filter(Item.deleted_at.is_(None))

            # Apply search across multiple fields
            search_conditions = [Item.title.contains(query)]
            if Item.sku is not None:
                search_conditions.append(Item.sku.contains(query))

            # Search in Tag relationship AND legacy tags_text field
            from ..models.tag import Tag
            tag_search_conditions = []
            tag_search_conditions.append(Item.tags.any(Tag.name.contains(query)))
            if Item.tags_text is not None:
                tag_search_conditions.append(Item.tags_text.contains(query))
            search_conditions.append(or_(*tag_search_conditions))

            if Item.usage_notes is not None:
                search_conditions.append(Item.usage_notes.contains(query))

            q = q.filter(or_(*search_conditions))

            # Apply filters
            if category_id:
                q = q.filter(Item.category_id == category_id)
            if location_id:
                q = q.filter(Item.location_id == location_id)
            if inventory_id:
                q = q.filter(Item.inventory_id == inventory_id)

            # Limit and execute
            items = q.limit(limit).all()

            # Format results
            results = []
            for item in items:
                results.append({
                    'id': item.id,
                    'sku': item.sku,
                    'title': item.title,
                    'category': item.category.name if item.category else None,
                    'location': item.location.name if item.location else None,
                    'inventory_id': item.inventory_id,
                    'quantity_available': item.quantity_available,
                    'quantity_total': item.quantity_total,
                    'cost_per_unit': item.cost_per_unit,
                    'low_stock': item.quantity_available < item.low_stock_threshold if item.low_stock_threshold else False
                })

            return AgentResponse(success=True, data={'items': results, 'count': len(results)})

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='SEARCH_FAILED')

    def get_item(self, id_or_sku: str) -> AgentResponse:
        """Get full item details by ID or SKU

        Returns: Complete item info with order history and stock levels
        """
        try:
            # Try to parse as integer ID
            try:
                item_id = int(id_or_sku)
                item = self.db.query(Item).filter(
                    Item.id == item_id,
                    Item.deleted_at.is_(None)
                ).options(
                    joinedload(Item.order_items).joinedload(OrderItem.order)
                ).first()
            except ValueError:
                # Search by SKU
                item = self.db.query(Item).filter(
                    Item.sku == id_or_sku,
                    Item.deleted_at.is_(None)
                ).options(
                    joinedload(Item.order_items).joinedload(OrderItem.order)
                ).first()

            if not item:
                return AgentResponse(
                    success=False,
                    error=f"Item '{id_or_sku}' not found",
                    error_type='ITEM_NOT_FOUND'
                )

            # Get transaction history
            transactions = self.stock_service.get_transaction_history(item.id, limit=10)

            # Format result
            result = {
                'id': item.id,
                'sku': item.sku,
                'title': item.title,
                'category': item.category.name if item.category else None,
                'location': item.location.name if item.location else None,
                'storage_container': item.storage_container,
                'inventory_id': item.inventory_id,
                'quantity_available': item.quantity_available,
                'quantity_total': item.quantity_total,
                'quantity_used': item.quantity_used,
                'quantity_reserved': item.quantity_reserved,
                'cost_per_unit': item.cost_per_unit,
                'low_stock_threshold': item.low_stock_threshold,
                'usage_notes': item.usage_notes,
                'tags': [tag.name for tag in item.tags] if item.tags else [],
                'date_added': item.date_added.isoformat() if item.date_added else None,
                'recent_transactions': [
                    {
                        'type': t.transaction_type,
                        'quantity': t.quantity_change,
                        'reason': t.reason,
                        'notes': t.notes,
                        'date': t.created_at.isoformat()
                    } for t in transactions
                ],
                'orders': [
                    {
                        'supplier': oi.order.supplier,
                        'date': oi.order.order_date.isoformat() if oi.order.order_date else None,
                        'quantity': oi.quantity_ordered,
                        'unit_price': oi.price_per_unit
                    } for oi in item.order_items
                ] if item.order_items else []
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='ITEM_FETCH_FAILED')

    def check_stock(self, item_id: int) -> AgentResponse:
        """Check current stock levels

        Returns: Stock status with low stock warning
        """
        try:
            item = self.db.query(Item).filter(
                Item.id == item_id,
                Item.deleted_at.is_(None)
            ).first()

            if not item:
                return AgentResponse(
                    success=False,
                    error=f"Item {item_id} not found",
                    error_type='ITEM_NOT_FOUND'
                )

            result = {
                'item_id': item.id,
                'sku': item.sku,
                'title': item.title,
                'quantity_available': item.quantity_available,
                'quantity_reserved': item.quantity_reserved,
                'quantity_used': item.quantity_used,
                'quantity_total': item.quantity_total,
                'low_stock_threshold': item.low_stock_threshold,
                'is_low_stock': item.quantity_available < item.low_stock_threshold if item.low_stock_threshold else False
            }

            warnings = []
            if result['is_low_stock']:
                warnings.append({
                    'type': 'low_stock',
                    'message': f"Stock is below threshold ({item.low_stock_threshold})"
                })

            return AgentResponse(success=True, data=result, warnings=warnings if warnings else None)

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='STOCK_CHECK_FAILED')

    def find_similar(
        self,
        query: Optional[str] = None,
        item_id: Optional[int] = None,
        category_id: Optional[int] = None,
        limit: int = 10
    ) -> AgentResponse:
        """Find similar items using fuzzy matching

        Returns: Similar items with similarity scores and match reasons
        Use: Find substitutes, check before ordering
        """
        try:
            # Get reference item if item_id provided
            reference_item = None
            if item_id:
                reference_item = self.db.query(Item).filter(
                    Item.id == item_id,
                    Item.deleted_at.is_(None)
                ).first()
                if not reference_item:
                    return AgentResponse(
                        success=False,
                        error=f"Reference item {item_id} not found",
                        error_type='ITEM_NOT_FOUND'
                    )

            # Build search query
            q = self.db.query(Item).filter(Item.deleted_at.is_(None))

            # If we have a reference item, use its category
            if reference_item and not category_id:
                category_id = reference_item.category_id

            if category_id:
                q = q.filter(Item.category_id == category_id)

            # Get search term
            search_term = query
            if not search_term and reference_item:
                search_term = reference_item.title

            if search_term:
                # Simple keyword matching (can be enhanced with fuzzy matching)
                search_conditions = [Item.title.contains(search_term)]
                if Item.tags is not None:
                    search_conditions.append(Item.tags.contains(search_term))
                q = q.filter(or_(*search_conditions))

            # Exclude the reference item itself
            if item_id:
                q = q.filter(Item.id != item_id)

            items = q.limit(limit).all()

            # Calculate similarity scores (simplified)
            results = []
            for item in items:
                score = 0.0
                reasons = []

                # Same category
                if reference_item and item.category_id == reference_item.category_id:
                    score += 0.3
                    reasons.append('same_category')

                # Title similarity (very basic)
                if search_term and search_term.lower() in item.title.lower():
                    score += 0.5
                    reasons.append('title_match')

                # Same tags
                if reference_item and reference_item.tags and item.tags:
                    if reference_item.tags == item.tags:
                        score += 0.2
                        reasons.append('same_tags')

                results.append({
                    'id': item.id,
                    'sku': item.sku,
                    'title': item.title,
                    'category': item.category.name if item.category else None,
                    'quantity_available': item.quantity_available,
                    'cost_per_unit': item.cost_per_unit,
                    'similarity_score': score,
                    'match_reasons': reasons
                })

            # Sort by similarity score
            results.sort(key=lambda x: x['similarity_score'], reverse=True)

            return AgentResponse(success=True, data={'items': results, 'count': len(results)})

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='SIMILARITY_SEARCH_FAILED')

    def build_project_bom(
        self,
        project_description: str,
        required_parts: Optional[List[str]] = None,
        allow_substitutions: bool = True,
        inventory_id: Optional[int] = None
    ) -> AgentResponse:
        """Build Bill of Materials from inventory

        Returns: Matched parts, missing parts, can_build status
        Use: "What can I build with what I have?"
        """
        try:
            # Parse required parts from description or list
            if not required_parts:
                # Simple keyword extraction (can be enhanced with AI)
                # For now, just return error
                return AgentResponse(
                    success=False,
                    error="required_parts list must be provided",
                    error_type='VALIDATION_ERROR'
                )

            matched_parts = []
            missing_parts = []
            substitutions = []

            for part_query in required_parts:
                # Search for exact match
                q = self.db.query(Item).filter(
                    Item.deleted_at.is_(None),
                    or_(
                        Item.title.contains(part_query),
                        Item.sku.contains(part_query) if Item.sku else False
                    )
                )

                if inventory_id:
                    q = q.filter(Item.inventory_id == inventory_id)

                items = q.all()

                if items:
                    # Find best match with available stock
                    best_match = None
                    for item in items:
                        if item.quantity_available > 0:
                            best_match = item
                            break

                    if not best_match and items:
                        best_match = items[0]  # Use first even if out of stock

                    if best_match:
                        matched_parts.append({
                            'query': part_query,
                            'item_id': best_match.id,
                            'sku': best_match.sku,
                            'title': best_match.title,
                            'quantity_available': best_match.quantity_available,
                            'in_stock': best_match.quantity_available > 0
                        })
                    else:
                        missing_parts.append(part_query)
                else:
                    # Try to find substitution if allowed
                    if allow_substitutions:
                        similar_result = self.find_similar(query=part_query, limit=3)
                        if similar_result.success and similar_result.data['items']:
                            best_sub = similar_result.data['items'][0]
                            if best_sub['similarity_score'] > SIMILARITY_THRESHOLD_DEFAULT:
                                substitutions.append({
                                    'original_query': part_query,
                                    'substitute_id': best_sub['id'],
                                    'substitute_title': best_sub['title'],
                                    'similarity_score': best_sub['similarity_score'],
                                    'quantity_available': best_sub['quantity_available']
                                })
                                continue

                    missing_parts.append(part_query)

            # Determine if project can be built
            can_build = len(missing_parts) == 0 and all(
                p['in_stock'] for p in matched_parts
            )

            result = {
                'project_description': project_description,
                'matched_parts': matched_parts,
                'substitutions': substitutions,
                'missing_parts': missing_parts,
                'can_build': can_build,
                'summary': {
                    'total_parts': len(required_parts),
                    'matched': len(matched_parts),
                    'substitutions': len(substitutions),
                    'missing': len(missing_parts)
                }
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='BOM_BUILD_FAILED')

    def list_inventories(self) -> AgentResponse:
        """List all inventories with item counts and values

        Returns: All inventories with statistics
        """
        try:
            inventories = self.db.query(Inventory).all()

            results = []
            for inv in inventories:
                # Count items and calculate total value
                items = self.db.query(Item).filter(
                    Item.inventory_id == inv.id,
                    Item.deleted_at.is_(None)
                ).all()

                total_items = len(items)
                total_value = sum(
                    (item.quantity_total * item.cost_per_unit) if item.cost_per_unit else 0
                    for item in items
                )

                results.append({
                    'id': inv.id,
                    'name': inv.name,
                    'description': inv.description,
                    'is_default': inv.is_default,
                    'item_count': total_items,
                    'total_value': round(total_value, 2)
                })

            return AgentResponse(success=True, data={'inventories': results, 'count': len(results)})

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='INVENTORY_LIST_FAILED')

    # ========================================
    # 2. STOCK OPERATIONS (4 tools)
    # ========================================

    def add_stock(
        self,
        item_id: int,
        quantity: int,
        reason: str,
        notes: Optional[str] = None
    ) -> AgentResponse:
        """Add stock to item

        Returns: Updated stock levels and transaction record
        """
        try:
            item = self.stock_service.add_stock(
                item_id=item_id,
                quantity=quantity,
                reason=reason,
                notes=notes
            )

            result = {
                'item_id': item.id,
                'sku': item.sku,
                'title': item.title,
                'quantity_available': item.quantity_available,
                'quantity_total': item.quantity_total,
                'transaction': {
                    'type': 'add',
                    'quantity': quantity,
                    'reason': reason,
                    'notes': notes
                }
            }

            return AgentResponse(success=True, data=result)

        except ValueError as e:
            return AgentResponse(success=False, error=str(e), error_type='ITEM_NOT_FOUND')
        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='STOCK_ADD_FAILED')

    def remove_stock(
        self,
        item_id: int,
        quantity: int,
        reason: str,
        notes: Optional[str] = None
    ) -> AgentResponse:
        """Remove stock from item

        Returns: Updated stock levels and transaction record
        """
        try:
            # Validate operation
            item = self.db.query(Item).filter(Item.id == item_id).first()
            if not item:
                return AgentResponse(
                    success=False,
                    error=f"Item {item_id} not found",
                    error_type='ITEM_NOT_FOUND'
                )

            validation = self.stock_service.validate_operation(item, 'remove', quantity)

            # Perform operation
            item = self.stock_service.remove_stock(
                item_id=item_id,
                quantity=quantity,
                reason=reason,
                notes=notes
            )

            result = {
                'item_id': item.id,
                'sku': item.sku,
                'title': item.title,
                'quantity_available': item.quantity_available,
                'quantity_used': item.quantity_used,
                'transaction': {
                    'type': 'remove',
                    'quantity': quantity,
                    'reason': reason,
                    'notes': notes
                }
            }

            return AgentResponse(
                success=True,
                data=result,
                warnings=validation['warnings'] if validation['warnings'] else None
            )

        except ValueError as e:
            return AgentResponse(success=False, error=str(e), error_type='ITEM_NOT_FOUND')
        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='STOCK_REMOVE_FAILED')

    def reserve_stock(
        self,
        item_id: int,
        quantity: int,
        project: str,
        notes: Optional[str] = None
    ) -> AgentResponse:
        """Reserve stock for a project

        Returns: Updated stock levels with reserved quantity
        """
        try:
            item = self.stock_service.reserve_stock(
                item_id=item_id,
                quantity=quantity,
                reason=f"Reserved for project: {project}",
                notes=notes
            )

            result = {
                'item_id': item.id,
                'sku': item.sku,
                'title': item.title,
                'quantity_available': item.quantity_available,
                'quantity_reserved': item.quantity_reserved,
                'transaction': {
                    'type': 'reserve',
                    'quantity': quantity,
                    'project': project,
                    'notes': notes
                }
            }

            return AgentResponse(success=True, data=result)

        except ValueError as e:
            return AgentResponse(success=False, error=str(e), error_type='ITEM_NOT_FOUND')
        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='STOCK_RESERVE_FAILED')

    def move_item_to_inventory(
        self,
        item_id: int,
        to_inventory_id: int,
        reason: Optional[str] = None
    ) -> AgentResponse:
        """Move item to different inventory

        Returns: Confirmation with new inventory assignment
        """
        try:
            # Check if item exists
            item = self.db.query(Item).filter(
                Item.id == item_id,
                Item.deleted_at.is_(None)
            ).first()

            if not item:
                return AgentResponse(
                    success=False,
                    error=f"Item {item_id} not found",
                    error_type='ITEM_NOT_FOUND'
                )

            # Check if target inventory exists
            target_inv = self.db.query(Inventory).filter(Inventory.id == to_inventory_id).first()
            if not target_inv:
                return AgentResponse(
                    success=False,
                    error=f"Inventory {to_inventory_id} not found",
                    error_type='INVENTORY_NOT_FOUND'
                )

            # Store old inventory for transaction
            from_inventory_id = item.inventory_id

            # Update item's inventory
            item.inventory_id = to_inventory_id

            # Create transaction record
            transaction = Transaction(
                item_id=item.id,
                transaction_type='move',
                quantity_change=0,
                quantity_before=item.quantity_available,
                quantity_after=item.quantity_available,
                reason=reason or f'Moved to inventory: {target_inv.name}',
                notes=f'From inventory {from_inventory_id} to {to_inventory_id}',
                created_at=datetime.now()
            )
            self.db.add(transaction)

            self.db.commit()
            self.db.refresh(item)

            result = {
                'item_id': item.id,
                'sku': item.sku,
                'title': item.title,
                'from_inventory_id': from_inventory_id,
                'to_inventory_id': to_inventory_id,
                'to_inventory_name': target_inv.name
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            self.db.rollback()
            return AgentResponse(success=False, error=str(e), error_type='MOVE_FAILED')

    # ========================================
    # 3. USAGE TRACKING (4 tools)
    # ========================================

    def _normalize_project_name(self, name: str) -> str:
        """Normalize project name to lowercase-with-hyphens"""
        # Convert to lowercase, replace spaces and underscores with hyphens
        normalized = re.sub(r'[_\s]+', '-', name.lower())
        # Remove any characters that aren't alphanumeric or hyphens
        normalized = re.sub(r'[^a-z0-9-]', '', normalized)
        # Remove duplicate hyphens
        normalized = re.sub(r'-+', '-', normalized)
        # Remove leading/trailing hyphens
        normalized = normalized.strip('-')
        return normalized

    def record_usage(
        self,
        item_id: int,
        quantity: int,
        project: str,
        notes: Optional[str] = None,
        user: Optional[str] = None,
        temporary: bool = False
    ) -> AgentResponse:
        """Record item usage for a project

        Returns: Transaction record and updated stock
        Note: Project names normalized to lowercase-with-hyphens
        """
        try:
            # Normalize project name
            normalized_project = self._normalize_project_name(project)

            # Build notes with project and user info
            usage_notes = f"Project: {normalized_project}"
            if user:
                usage_notes += f" | User: {user}"
            if temporary:
                usage_notes += " | Status: TEMPORARY/BORROWED"
            if notes:
                usage_notes += f" | {notes}"

            # Remove stock using stock service
            item = self.stock_service.remove_stock(
                item_id=item_id,
                quantity=quantity,
                reason='Usage',
                notes=usage_notes
            )

            result = {
                'item_id': item.id,
                'sku': item.sku,
                'title': item.title,
                'quantity_used': quantity,
                'project': normalized_project,
                'project_original': project,
                'temporary': temporary,
                'user': user,
                'quantity_available': item.quantity_available,
                'quantity_total_used': item.quantity_used
            }

            return AgentResponse(success=True, data=result)

        except ValueError as e:
            return AgentResponse(success=False, error=str(e), error_type='ITEM_NOT_FOUND')
        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='USAGE_RECORD_FAILED')

    def undo_usage(
        self,
        transaction_id: int,
        reason: Optional[str] = None
    ) -> AgentResponse:
        """Undo a usage transaction (return borrowed items, fix mistakes)

        Returns: Reversed transaction and restored stock
        """
        try:
            # Find the transaction
            transaction = self.db.query(Transaction).filter(
                Transaction.id == transaction_id
            ).first()

            if not transaction:
                return AgentResponse(
                    success=False,
                    error=f"Transaction {transaction_id} not found",
                    error_type='TRANSACTION_NOT_FOUND'
                )

            if transaction.transaction_type != 'remove':
                return AgentResponse(
                    success=False,
                    error="Can only undo 'remove' type transactions",
                    error_type='INVALID_TRANSACTION_TYPE'
                )

            # Get the item
            item = self.db.query(Item).filter(Item.id == transaction.item_id).first()
            if not item:
                return AgentResponse(
                    success=False,
                    error=f"Item {transaction.item_id} not found",
                    error_type='ITEM_NOT_FOUND'
                )

            # Reverse the transaction
            quantity = abs(transaction.quantity_change)

            # Add stock back
            self.stock_service.add_stock(
                item_id=item.id,
                quantity=quantity,
                reason=reason or f"Undo transaction #{transaction_id}",
                notes=f"Reversed: {transaction.notes}"
            )

            # Also adjust quantity_used back down
            item.quantity_used -= quantity
            self.db.commit()
            self.db.refresh(item)

            result = {
                'transaction_id': transaction_id,
                'item_id': item.id,
                'sku': item.sku,
                'title': item.title,
                'quantity_restored': quantity,
                'quantity_available': item.quantity_available,
                'quantity_used': item.quantity_used,
                'original_transaction': {
                    'notes': transaction.notes,
                    'date': transaction.created_at.isoformat()
                }
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            self.db.rollback()
            return AgentResponse(success=False, error=str(e), error_type='UNDO_FAILED')

    def get_project_parts(self, project_name: str) -> AgentResponse:
        """Get all items used in a project

        Returns: All items used, total cost, project dates, status
        """
        try:
            # Normalize project name
            normalized_project = self._normalize_project_name(project_name)

            # Find all transactions with this project in notes
            transactions = self.db.query(Transaction).filter(
                Transaction.transaction_type == 'remove',
                Transaction.notes.contains(f"Project: {normalized_project}")
            ).options(joinedload(Transaction.item)).all()

            if not transactions:
                return AgentResponse(
                    success=True,
                    data={
                        'project_name': normalized_project,
                        'items': [],
                        'total_cost': 0,
                        'item_count': 0,
                        'message': 'No items found for this project'
                    }
                )

            # Group by item
            items_used = {}
            for t in transactions:
                item_id = t.item_id
                if item_id not in items_used:
                    items_used[item_id] = {
                        'item_id': item_id,
                        'sku': t.item.sku,
                        'title': t.item.title,
                        'quantity_used': 0,
                        'cost_per_unit': t.item.cost_per_unit,
                        'total_cost': 0,
                        'transactions': []
                    }

                quantity = abs(t.quantity_change)
                items_used[item_id]['quantity_used'] += quantity
                if t.item.cost_per_unit:
                    items_used[item_id]['total_cost'] += quantity * t.item.cost_per_unit

                items_used[item_id]['transactions'].append({
                    'id': t.id,
                    'quantity': quantity,
                    'date': t.created_at.isoformat(),
                    'notes': t.notes,
                    'temporary': 'TEMPORARY' in t.notes or 'BORROWED' in t.notes
                })

            items_list = list(items_used.values())
            total_cost = sum(item['total_cost'] for item in items_list)

            # Get project dates
            first_use = min(t.created_at for t in transactions)
            last_use = max(t.created_at for t in transactions)

            # Check if any items are temporary/borrowed
            has_borrowed = any(
                'TEMPORARY' in t.notes or 'BORROWED' in t.notes
                for t in transactions
            )

            result = {
                'project_name': normalized_project,
                'project_original': project_name,
                'items': items_list,
                'total_cost': round(total_cost, 2),
                'item_count': len(items_list),
                'first_use': first_use.isoformat(),
                'last_use': last_use.isoformat(),
                'status': 'has_borrowed_items' if has_borrowed else 'completed'
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='PROJECT_FETCH_FAILED')

    def get_item_usage_history(
        self,
        item_id: int,
        limit: int = 20
    ) -> AgentResponse:
        """Get list of projects/transactions where item was used

        Returns: Usage history with projects
        """
        try:
            # Find item
            item = self.db.query(Item).filter(
                Item.id == item_id,
                Item.deleted_at.is_(None)
            ).first()

            if not item:
                return AgentResponse(
                    success=False,
                    error=f"Item {item_id} not found",
                    error_type='ITEM_NOT_FOUND'
                )

            # Get usage transactions
            transactions = self.db.query(Transaction).filter(
                Transaction.item_id == item_id,
                Transaction.transaction_type == 'remove'
            ).order_by(Transaction.created_at.desc()).limit(limit).all()

            usage_list = []
            for t in transactions:
                # Extract project name from notes if present
                project = None
                if t.notes and 'Project:' in t.notes:
                    match = re.search(r'Project:\s*([^\|]+)', t.notes)
                    if match:
                        project = match.group(1).strip()

                usage_list.append({
                    'transaction_id': t.id,
                    'quantity': abs(t.quantity_change),
                    'project': project,
                    'date': t.created_at.isoformat(),
                    'reason': t.reason,
                    'notes': t.notes
                })

            result = {
                'item_id': item.id,
                'sku': item.sku,
                'title': item.title,
                'total_used': item.quantity_used,
                'usage_history': usage_list,
                'count': len(usage_list)
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='USAGE_HISTORY_FAILED')

    # ========================================
    # 4. IMPORT OPERATIONS (3 tools)
    # ========================================

    def parse_order(
        self,
        text: str,
        source: Optional[str] = None
    ) -> AgentResponse:
        """Parse order text and preview import

        Returns: Preview with duplicates detected, warnings, suggestions
        Critical: Shows existing stock levels, suggests skip/update/create_new
        """
        try:
            # Use existing import service
            preview = self.import_service.parse_and_preview(text, source)

            if not preview.success:
                return AgentResponse(
                    success=False,
                    error=preview.error,
                    error_type=preview.error_type or 'IMPORT_FAILED'
                )

            # Enhance preview with additional info
            for idx, item_data in enumerate(preview.items):
                if item_data.get('duplicate'):
                    dup = item_data['duplicate']
                    # Add stock level info
                    if dup.get('existing_item_id'):
                        existing = self.db.query(Item).filter(
                            Item.id == dup['existing_item_id']
                        ).first()
                        if existing:
                            dup['current_stock'] = existing.quantity_available
                            dup['current_total'] = existing.quantity_total

            return AgentResponse(
                success=True,
                data={
                    'preview_id': preview.preview_id,
                    'items': preview.items,
                    'duplicates_found': preview.duplicates_found,
                    'warnings': preview.warnings,
                    'suggestions': preview.suggestions
                }
            )

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='PARSE_FAILED')

    def execute_import(
        self,
        preview_data: Dict[str, Any],
        selected_indices: Optional[List[int]] = None,
        conflict_resolutions: Optional[Dict[int, str]] = None,
        inventory_id: Optional[int] = None
    ) -> AgentResponse:
        """Execute import after user confirmation

        Returns: Imported items, failed items, created order
        Required: User confirmation after preview
        """
        try:
            # Execute using import service
            result = self.import_service.execute_import(
                preview_data=preview_data,
                selected_indices=selected_indices,
                conflict_resolutions=conflict_resolutions,
                inventory_id=inventory_id
            )

            if not result.success:
                return AgentResponse(
                    success=False,
                    error=result.error,
                    error_type='IMPORT_EXECUTION_FAILED'
                )

            return AgentResponse(
                success=True,
                data={
                    'imported_items': result.imported_items,
                    'failed_items': result.failed_items,
                    'order_id': result.order_id,
                    'summary': result.summary
                }
            )

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='IMPORT_EXECUTION_FAILED')

    # ========================================
    # 5. ANALYSIS & REPORTING (3 tools)
    # ========================================

    def get_low_stock(self, threshold: Optional[int] = None) -> AgentResponse:
        """Get items below stock threshold

        Returns: Items below threshold
        """
        try:
            q = self.db.query(Item).filter(Item.deleted_at.is_(None))

            if threshold is not None:
                # Use provided threshold
                q = q.filter(Item.quantity_available < threshold)
            else:
                # Use item's own low_stock_threshold
                q = q.filter(
                    Item.low_stock_threshold.isnot(None),
                    Item.quantity_available < Item.low_stock_threshold
                )

            items = q.all()

            results = []
            for item in items:
                results.append({
                    'id': item.id,
                    'sku': item.sku,
                    'title': item.title,
                    'category': item.category.name if item.category else None,
                    'quantity_available': item.quantity_available,
                    'low_stock_threshold': item.low_stock_threshold or threshold,
                    'deficit': (item.low_stock_threshold or threshold) - item.quantity_available
                })

            return AgentResponse(success=True, data={'items': results, 'count': len(results)})

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='LOW_STOCK_REPORT_FAILED')

    def get_inventory_value(
        self,
        category_id: Optional[int] = None,
        location_id: Optional[int] = None,
        inventory_id: Optional[int] = None
    ) -> AgentResponse:
        """Calculate total inventory value

        Returns: Total value, breakdown by category/location
        """
        try:
            q = self.db.query(Item).filter(Item.deleted_at.is_(None))

            if category_id:
                q = q.filter(Item.category_id == category_id)
            if location_id:
                q = q.filter(Item.location_id == location_id)
            if inventory_id:
                q = q.filter(Item.inventory_id == inventory_id)

            items = q.all()

            total_value = 0
            by_category = {}
            by_location = {}

            for item in items:
                if item.cost_per_unit:
                    value = item.quantity_total * item.cost_per_unit
                    total_value += value

                    # Group by category
                    cat_name = item.category.name if item.category else 'Uncategorized'
                    if cat_name not in by_category:
                        by_category[cat_name] = 0
                    by_category[cat_name] += value

                    # Group by location
                    loc_name = item.location.name if item.location else 'No Location'
                    if loc_name not in by_location:
                        by_location[loc_name] = 0
                    by_location[loc_name] += value

            result = {
                'total_value': round(total_value, 2),
                'item_count': len(items),
                'by_category': {k: round(v, 2) for k, v in by_category.items()},
                'by_location': {k: round(v, 2) for k, v in by_location.items()}
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='VALUE_CALCULATION_FAILED')

    def get_recent_activity(
        self,
        days: int = 7,
        limit: int = 50
    ) -> AgentResponse:
        """Get recent transactions

        Returns: Recent transactions (adds, removes, usage)
        """
        try:
            since = datetime.now() - timedelta(days=days)

            transactions = self.db.query(Transaction).filter(
                Transaction.created_at >= since
            ).options(
                joinedload(Transaction.item)
            ).order_by(
                Transaction.created_at.desc()
            ).limit(limit).all()

            results = []
            for t in transactions:
                results.append({
                    'transaction_id': t.id,
                    'type': t.transaction_type,
                    'item_id': t.item_id,
                    'item_title': t.item.title if t.item else None,
                    'item_sku': t.item.sku if t.item else None,
                    'quantity_change': t.quantity_change,
                    'quantity_before': t.quantity_before,
                    'quantity_after': t.quantity_after,
                    'reason': t.reason,
                    'notes': t.notes,
                    'date': t.created_at.isoformat()
                })

            return AgentResponse(success=True, data={'transactions': results, 'count': len(results), 'days': days})

        except Exception as e:
            return AgentResponse(success=False, error=str(e), error_type='ACTIVITY_FETCH_FAILED')

    # ========================================
    # 6. ADMIN OPERATIONS (3 tools)
    # ========================================

    def create_category(
        self,
        name: str,
        parent_id: Optional[int] = None,
        description: Optional[str] = None
    ) -> AgentResponse:
        """Create new category (requires Admin access)

        Returns: Created category with ID
        """
        try:
            # Check if category already exists
            existing = self.db.query(Category).filter(
                Category.name == name,
                Category.parent_id == parent_id
            ).first()

            if existing:
                return AgentResponse(
                    success=False,
                    error=f"Category '{name}' already exists under this parent",
                    error_type='DUPLICATE_CATEGORY'
                )

            # Validate parent if provided
            if parent_id:
                parent = self.db.query(Category).filter(Category.id == parent_id).first()
                if not parent:
                    return AgentResponse(
                        success=False,
                        error=f"Parent category {parent_id} not found",
                        error_type='PARENT_NOT_FOUND'
                    )

            # Create category
            category = Category(
                name=name,
                parent_id=parent_id,
                description=description
            )
            self.db.add(category)
            self.db.commit()
            self.db.refresh(category)

            result = {
                'id': category.id,
                'name': category.name,
                'parent_id': category.parent_id,
                'description': category.description
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            self.db.rollback()
            return AgentResponse(success=False, error=str(e), error_type='CATEGORY_CREATE_FAILED')

    def create_location(
        self,
        name: str,
        parent_id: Optional[int] = None,
        description: Optional[str] = None
    ) -> AgentResponse:
        """Create new location (requires Admin access)

        Returns: Created location with ID
        """
        try:
            # Check if location already exists
            existing = self.db.query(Location).filter(
                Location.name == name,
                Location.parent_id == parent_id
            ).first()

            if existing:
                return AgentResponse(
                    success=False,
                    error=f"Location '{name}' already exists under this parent",
                    error_type='DUPLICATE_LOCATION'
                )

            # Validate parent if provided
            if parent_id:
                parent = self.db.query(Location).filter(Location.id == parent_id).first()
                if not parent:
                    return AgentResponse(
                        success=False,
                        error=f"Parent location {parent_id} not found",
                        error_type='PARENT_NOT_FOUND'
                    )

            # Create location
            location = Location(
                name=name,
                parent_id=parent_id,
                description=description
            )
            self.db.add(location)
            self.db.commit()
            self.db.refresh(location)

            result = {
                'id': location.id,
                'name': location.name,
                'parent_id': location.parent_id,
                'description': location.description
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            self.db.rollback()
            return AgentResponse(success=False, error=str(e), error_type='LOCATION_CREATE_FAILED')

    def modify_item(
        self,
        item_id: int,
        title: Optional[str] = None,
        sku: Optional[str] = None,
        cost_per_unit: Optional[float] = None,
        category_id: Optional[int] = None,
        location_id: Optional[int] = None,
        low_stock_threshold: Optional[int] = None
    ) -> AgentResponse:
        """Modify item properties (requires Admin access)

        Returns: Updated item
        """
        try:
            item = self.db.query(Item).filter(
                Item.id == item_id,
                Item.deleted_at.is_(None)
            ).first()

            if not item:
                return AgentResponse(
                    success=False,
                    error=f"Item {item_id} not found",
                    error_type='ITEM_NOT_FOUND'
                )

            # Update fields
            if title is not None:
                item.title = title
            if sku is not None:
                # Check for duplicate SKU
                existing = self.db.query(Item).filter(
                    Item.sku == sku,
                    Item.id != item_id
                ).first()
                if existing:
                    return AgentResponse(
                        success=False,
                        error=f"SKU '{sku}' already exists on another item",
                        error_type='DUPLICATE_SKU'
                    )
                item.sku = sku
            if cost_per_unit is not None:
                item.cost_per_unit = cost_per_unit
            if category_id is not None:
                # Validate category exists
                category = self.db.query(Category).filter(Category.id == category_id).first()
                if not category:
                    return AgentResponse(
                        success=False,
                        error=f"Category {category_id} not found",
                        error_type='CATEGORY_NOT_FOUND'
                    )
                item.category_id = category_id
            if location_id is not None:
                # Validate location exists
                location = self.db.query(Location).filter(Location.id == location_id).first()
                if not location:
                    return AgentResponse(
                        success=False,
                        error=f"Location {location_id} not found",
                        error_type='LOCATION_NOT_FOUND'
                    )
                item.location_id = location_id
            if low_stock_threshold is not None:
                item.low_stock_threshold = low_stock_threshold

            self.db.commit()
            self.db.refresh(item)

            result = {
                'id': item.id,
                'sku': item.sku,
                'title': item.title,
                'cost_per_unit': item.cost_per_unit,
                'category_id': item.category_id,
                'location_id': item.location_id,
                'low_stock_threshold': item.low_stock_threshold
            }

            return AgentResponse(success=True, data=result)

        except Exception as e:
            self.db.rollback()
            return AgentResponse(success=False, error=str(e), error_type='ITEM_MODIFY_FAILED')
