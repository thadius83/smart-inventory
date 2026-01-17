"""
Report Service - Generate useful analytics and reports
"""
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from ..models.item import Item
from ..models.transaction import Transaction
from ..models.category import Category
from ..models.location import Location
from ..models.order import Order, OrderItem
from ..constants import DAYS_PER_MONTH


class ReportService:
    """Service for generating inventory reports"""

    def __init__(self, db: Session):
        self.db = db

    def most_frequent_items(self, limit: int = 20, inventory_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get most frequently used items based on transaction count

        Args:
            limit: Maximum number of items to return
            inventory_id: Filter by inventory

        Returns:
            List of items with usage statistics
        """
        query = (
            self.db.query(
                Item.id,
                Item.sku,
                Item.title,
                Item.quantity_available,
                Item.quantity_used,
                Category.name.label('category_name'),
                func.count(Transaction.id).label('usage_count'),
                func.sum(Transaction.quantity_change).label('total_quantity_used')
            )
            .join(Transaction, Item.id == Transaction.item_id)
            .outerjoin(Category, Item.category_id == Category.id)
            .filter(Transaction.transaction_type == 'remove')
            .filter(Item.deleted_at.is_(None))
        )

        if inventory_id:
            query = query.filter(Item.inventory_id == inventory_id)

        query = (
            query.group_by(Item.id)
            .order_by(func.count(Transaction.id).desc())
            .limit(limit)
        )

        results = query.all()

        return [
            {
                'item_id': r.id,
                'sku': r.sku,
                'title': r.title,
                'category': r.category_name or 'Uncategorized',
                'available': r.quantity_available,
                'total_used': r.quantity_used,
                'usage_count': r.usage_count,
                'total_quantity_used': abs(r.total_quantity_used) if r.total_quantity_used else 0
            }
            for r in results
        ]

    def dead_stock_items(self, months: int = 6, inventory_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get items not used in specified number of months

        Args:
            months: Number of months to check (default 6)
            inventory_id: Filter by inventory

        Returns:
            List of unused items
        """
        cutoff_date = datetime.utcnow() - timedelta(days=months * DAYS_PER_MONTH)

        # Find items with no transactions after cutoff date
        # Use subquery to find items with recent transactions
        recent_transactions_subquery = (
            self.db.query(Transaction.item_id)
            .filter(Transaction.transaction_type == 'remove')
            .filter(Transaction.created_at >= cutoff_date)
            .distinct()
        )

        query = (
            self.db.query(
                Item.id,
                Item.sku,
                Item.title,
                Item.quantity_available,
                Item.quantity_total,
                Item.date_added,
                Category.name.label('category_name'),
                Location.name.label('location_name'),
                func.max(Transaction.created_at).label('last_used')
            )
            .outerjoin(Transaction, and_(
                Item.id == Transaction.item_id,
                Transaction.transaction_type == 'remove'
            ))
            .outerjoin(Category, Item.category_id == Category.id)
            .outerjoin(Location, Item.location_id == Location.id)
            .filter(Item.deleted_at.is_(None))
            .filter(Item.id.notin_(recent_transactions_subquery))
        )

        if inventory_id:
            query = query.filter(Item.inventory_id == inventory_id)

        query = query.group_by(Item.id).order_by(Item.date_added.desc())

        results = query.all()

        return [
            {
                'item_id': r.id,
                'sku': r.sku,
                'title': r.title,
                'category': r.category_name or 'Uncategorized',
                'location': r.location_name or 'Unknown',
                'quantity_available': r.quantity_available,
                'quantity_total': r.quantity_total,
                'date_added': r.date_added.isoformat() if r.date_added else None,
                'last_used': r.last_used.isoformat() if r.last_used else None,
                'days_since_added': (datetime.utcnow() - r.date_added).days if r.date_added else None
            }
            for r in results
        ]

    def unclassified_items(self, inventory_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get items missing category or location

        Args:
            inventory_id: Filter by inventory

        Returns:
            List of unclassified items
        """
        query = (
            self.db.query(
                Item.id,
                Item.sku,
                Item.title,
                Item.quantity_available,
                Item.date_added,
                Category.name.label('category_name'),
                Location.name.label('location_name')
            )
            .outerjoin(Category, Item.category_id == Category.id)
            .outerjoin(Location, Item.location_id == Location.id)
            .filter(Item.deleted_at.is_(None))
            .filter(or_(
                Item.category_id.is_(None),
                Item.location_id.is_(None)
            ))
        )

        if inventory_id:
            query = query.filter(Item.inventory_id == inventory_id)

        query = query.order_by(Item.date_added.desc())

        results = query.all()

        return [
            {
                'item_id': r.id,
                'sku': r.sku,
                'title': r.title,
                'category': r.category_name,
                'location': r.location_name,
                'missing': {
                    'category': r.category_name is None,
                    'location': r.location_name is None
                },
                'quantity_available': r.quantity_available,
                'date_added': r.date_added.isoformat() if r.date_added else None
            }
            for r in results
        ]

    def purchases_by_period(self, period: str = 'month', start_date: Optional[datetime] = None,
                           end_date: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """
        Get purchase statistics grouped by time period

        Args:
            period: 'month' or 'quarter'
            start_date: Start date for filtering (default: 1 year ago)
            end_date: End date for filtering (default: now)

        Returns:
            List of periods with purchase statistics
        """
        if not start_date:
            start_date = datetime.utcnow() - timedelta(days=365)
        if not end_date:
            end_date = datetime.utcnow()

        # Always query by month
        period_expr = func.strftime('%Y-%m', Order.order_date)

        query = (
            self.db.query(
                period_expr.label('period'),
                func.count(Order.id).label('order_count'),
                func.sum(Order.total_cost).label('total_spent'),
                func.avg(Order.total_cost).label('avg_order_cost')
            )
            .filter(Order.order_date.isnot(None))
            .filter(Order.order_date >= start_date)
            .filter(Order.order_date <= end_date)
            .group_by('period')
            .order_by('period')
        )

        results = query.all()

        # If quarterly, group months into quarters
        if period == 'quarter':
            quarterly_data = {}
            for r in results:
                year, month = r.period.split('-')
                quarter = (int(month) - 1) // 3 + 1
                quarter_key = f"{year}-Q{quarter}"

                if quarter_key not in quarterly_data:
                    quarterly_data[quarter_key] = {
                        'period': quarter_key,
                        'period_type': 'quarter',
                        'order_count': 0,
                        'total_spent': 0.0
                    }

                quarterly_data[quarter_key]['order_count'] += r.order_count
                quarterly_data[quarter_key]['total_spent'] += float(r.total_spent) if r.total_spent else 0.0

            # Calculate averages
            for qdata in quarterly_data.values():
                if qdata['order_count'] > 0:
                    qdata['avg_order_cost'] = qdata['total_spent'] / qdata['order_count']
                else:
                    qdata['avg_order_cost'] = 0.0

            return sorted(quarterly_data.values(), key=lambda x: x['period'])
        else:
            return [
                {
                    'period': r.period,
                    'period_type': 'month',
                    'order_count': r.order_count,
                    'total_spent': float(r.total_spent) if r.total_spent else 0.0,
                    'avg_order_cost': float(r.avg_order_cost) if r.avg_order_cost else 0.0
                }
                for r in results
            ]

    def age_distribution(self, inventory_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Get distribution of item ages in inventory

        Args:
            inventory_id: Filter by inventory

        Returns:
            Age distribution statistics
        """
        query = (
            self.db.query(
                Item.id,
                Item.title,
                Item.date_added,
                Item.quantity_available
            )
            .filter(Item.deleted_at.is_(None))
            .filter(Item.date_added.isnot(None))
        )

        if inventory_id:
            query = query.filter(Item.inventory_id == inventory_id)

        items = query.all()

        # Calculate age buckets
        now = datetime.utcnow()
        buckets = {
            '0-3 months': [],
            '3-6 months': [],
            '6-12 months': [],
            '1-2 years': [],
            '2+ years': []
        }

        for item in items:
            if not item.date_added:
                continue

            age_days = (now - item.date_added).days

            if age_days <= 90:
                buckets['0-3 months'].append(item)
            elif age_days <= 180:
                buckets['3-6 months'].append(item)
            elif age_days <= 365:
                buckets['6-12 months'].append(item)
            elif age_days <= 730:
                buckets['1-2 years'].append(item)
            else:
                buckets['2+ years'].append(item)

        # Calculate statistics for each bucket
        distribution = []
        for bucket_name, bucket_items in buckets.items():
            distribution.append({
                'age_range': bucket_name,
                'item_count': len(bucket_items),
                'total_quantity': sum(item.quantity_available for item in bucket_items)
            })

        return {
            'distribution': distribution,
            'total_items': len(items),
            'average_age_days': sum((now - item.date_added).days for item in items) / len(items) if items else 0
        }

    def low_stock_reorder(self, threshold: int = 10, inventory_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get items below reorder threshold (excludes one-off items with total <= 1)

        Args:
            threshold: Quantity threshold for reorder
            inventory_id: Filter by inventory

        Returns:
            List of low stock items with last transaction date
        """
        query = (
            self.db.query(
                Item.id,
                Item.sku,
                Item.title,
                Item.quantity_available,
                Item.quantity_total,
                Item.quantity_used,
                Item.quantity_reserved,
                Category.name.label('category_name'),
                Location.name.label('location_name')
            )
            .outerjoin(Category, Item.category_id == Category.id)
            .outerjoin(Location, Item.location_id == Location.id)
            .filter(Item.deleted_at.is_(None))
            .filter(Item.quantity_available <= threshold)
            .filter(Item.quantity_available > 0)
            .filter(Item.quantity_total > 1)  # Exclude one-off items
        )

        if inventory_id:
            query = query.filter(Item.inventory_id == inventory_id)

        query = query.order_by(Item.quantity_available.asc())

        results = query.all()

        items = []
        for r in results:
            # Get last reserve/remove transaction for this item
            last_txn = (
                self.db.query(Transaction)
                .filter(Transaction.item_id == r.id)
                .filter(Transaction.transaction_type.in_(['reserve', 'remove']))
                .order_by(Transaction.created_at.desc())
                .first()
            )

            items.append({
                'item_id': r.id,
                'sku': r.sku,
                'title': r.title,
                'category': r.category_name or 'Uncategorized',
                'location': r.location_name or 'Unknown',
                'quantity_available': r.quantity_available,
                'quantity_total': r.quantity_total,
                'quantity_used': r.quantity_used,
                'quantity_reserved': r.quantity_reserved,
                'last_transaction_at': last_txn.created_at.isoformat() if last_txn else None,
                'reorder_urgency': 'critical' if r.quantity_available <= 2 else 'low' if r.quantity_available <= threshold / 2 else 'normal'
            })

        return items

    def reorder_list(self, inventory_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get items that are out of stock but have been used/reserved (reorder candidates)
        """
        query = (
            self.db.query(
                Item.id,
                Item.sku,
                Item.title,
                Item.quantity_available,
                Item.quantity_total,
                Item.quantity_used,
                Item.quantity_reserved,
                Category.name.label('category_name'),
                Location.name.label('location_name')
            )
            .outerjoin(Category, Item.category_id == Category.id)
            .outerjoin(Location, Item.location_id == Location.id)
            .filter(Item.deleted_at.is_(None))
            .filter(Item.quantity_available <= 0)
            .filter(or_(Item.quantity_used > 0, Item.quantity_reserved > 0))
        )

        if inventory_id:
            query = query.filter(Item.inventory_id == inventory_id)

        query = query.order_by(Item.quantity_available.asc())

        results = query.all()

        items = []
        for r in results:
            last_txn = (
                self.db.query(Transaction)
                .filter(Transaction.item_id == r.id)
                .filter(Transaction.transaction_type.in_(['reserve', 'remove', 'consume']))
                .order_by(Transaction.created_at.desc())
                .first()
            )

            items.append({
                'item_id': r.id,
                'sku': r.sku,
                'title': r.title,
                'category': r.category_name or 'Uncategorized',
                'location': r.location_name or 'Unknown',
                'quantity_available': r.quantity_available,
                'quantity_total': r.quantity_total,
                'quantity_used': r.quantity_used,
                'quantity_reserved': r.quantity_reserved,
                'last_transaction_at': last_txn.created_at.isoformat() if last_txn else None,
                'reorder_urgency': 'critical'
            })

        return items

    def inventory_value(self, inventory_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Get total inventory value and breakdown by category

        Args:
            inventory_id: Filter by inventory

        Returns:
            Value statistics
        """
        query = (
            self.db.query(
                Item.id,
                Item.title,
                Item.quantity_total,
                Item.cost_per_unit,
                Category.name.label('category_name')
            )
            .outerjoin(Category, Item.category_id == Category.id)
            .filter(Item.deleted_at.is_(None))
            .filter(Item.cost_per_unit.isnot(None))
        )

        if inventory_id:
            query = query.filter(Item.inventory_id == inventory_id)

        items = query.all()

        total_value = sum((item.quantity_total or 0) * (item.cost_per_unit or 0) for item in items)
        total_items = len(items)

        # Group by category
        category_values = {}
        for item in items:
            cat = item.category_name or 'Uncategorized'
            if cat not in category_values:
                category_values[cat] = {'value': 0.0, 'item_count': 0}

            item_value = (item.quantity_total or 0) * (item.cost_per_unit or 0)
            category_values[cat]['value'] += item_value
            category_values[cat]['item_count'] += 1

        category_breakdown = [
            {
                'category': cat,
                'total_value': data['value'],
                'item_count': data['item_count'],
                'percentage': (data['value'] / total_value * 100) if total_value > 0 else 0
            }
            for cat, data in sorted(category_values.items(), key=lambda x: x[1]['value'], reverse=True)
        ]

        return {
            'total_value': total_value,
            'total_items': total_items,
            'average_item_value': total_value / total_items if total_items > 0 else 0,
            'category_breakdown': category_breakdown
        }

    def project_costs(self, inventory_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get cost per project based on usage

        Args:
            inventory_id: Filter by inventory

        Returns:
            List of projects with costs
        """
        # Get all transactions with project info in notes (format: "Project: project-name | ...")
        query = (
            self.db.query(
                Transaction.id,
                Transaction.item_id,
                Transaction.quantity_change,
                Transaction.notes,
                Item.cost_per_unit
            )
            .join(Item, Transaction.item_id == Item.id)
            .filter(Transaction.transaction_type == 'remove')
            .filter(Transaction.notes.isnot(None))
            .filter(Transaction.notes.like('%Project:%'))
            .filter(Item.deleted_at.is_(None))
        )

        if inventory_id:
            query = query.filter(Item.inventory_id == inventory_id)

        transactions = query.all()

        # Parse project names from notes and group
        projects = {}
        for t in transactions:
            # Extract project name from notes (format: "Project: project-name | ...")
            import re
            match = re.search(r'Project:\s*([^|]+)', t.notes)
            if not match:
                continue

            project_name = match.group(1).strip()

            if project_name not in projects:
                projects[project_name] = {
                    'items': set(),
                    'total_quantity': 0,
                    'total_cost': 0.0
                }

            projects[project_name]['items'].add(t.item_id)
            projects[project_name]['total_quantity'] += abs(t.quantity_change)

            if t.cost_per_unit:
                projects[project_name]['total_cost'] += abs(t.quantity_change) * float(t.cost_per_unit)

        # Convert to list
        project_data = [
            {
                'project': name,
                'unique_items': len(data['items']),
                'total_quantity_used': data['total_quantity'],
                'estimated_cost': data['total_cost']
            }
            for name, data in projects.items()
        ]

        return sorted(project_data, key=lambda x: x['estimated_cost'], reverse=True)

    def price_changes(self, min_change_percent: float = 10.0) -> List[Dict[str, Any]]:
        """
        Detect items where price changed significantly between orders

        Args:
            min_change_percent: Minimum % change to report

        Returns:
            List of items with price changes
        """
        # Get items with multiple orders
        query = (
            self.db.query(
                Item.id,
                Item.sku,
                Item.title,
                Item.cost_per_unit.label('current_price'),
                OrderItem.price_per_unit,
                Order.order_date,
                Order.supplier
            )
            .join(OrderItem, Item.id == OrderItem.item_id)
            .join(Order, OrderItem.order_id == Order.id)
            .filter(Item.deleted_at.is_(None))
            .filter(OrderItem.price_per_unit.isnot(None))
            .filter(Item.cost_per_unit.isnot(None))
            .order_by(Item.id, Order.order_date.desc())
        )

        results = query.all()

        # Group by item and find price changes
        item_prices = {}
        for r in results:
            if r.id not in item_prices:
                item_prices[r.id] = {
                    'sku': r.sku,
                    'title': r.title,
                    'current_price': float(r.current_price),
                    'orders': []
                }

            item_prices[r.id]['orders'].append({
                'price': float(r.price_per_unit),
                'date': r.order_date,
                'supplier': r.supplier
            })

        price_changes = []
        for item_id, data in item_prices.items():
            if len(data['orders']) < 2:
                continue

            # Sort by date
            data['orders'].sort(key=lambda x: x['date'] if x['date'] else datetime.min)

            # Compare first and last
            oldest = data['orders'][0]
            newest = data['orders'][-1]

            if oldest['price'] > 0:
                change_percent = ((newest['price'] - oldest['price']) / oldest['price']) * 100

                if abs(change_percent) >= min_change_percent:
                    price_changes.append({
                        'item_id': item_id,
                        'sku': data['sku'],
                        'title': data['title'],
                        'current_price': data['current_price'],
                        'first_price': oldest['price'],
                        'latest_price': newest['price'],
                        'price_change_percent': change_percent,
                        'first_order_date': oldest['date'].isoformat() if oldest['date'] else None,
                        'latest_order_date': newest['date'].isoformat() if newest['date'] else None,
                        'order_count': len(data['orders'])
                    })

        return sorted(price_changes, key=lambda x: abs(x['price_change_percent']), reverse=True)

    def potential_duplicates(self, similarity_threshold: float = 0.8) -> List[Dict[str, Any]]:
        """
        Find potential duplicate items based on title similarity

        Args:
            similarity_threshold: Similarity score threshold (0-1)

        Returns:
            List of potential duplicate pairs with order information
        """
        # Get items with their most recent order info
        items = (
            self.db.query(
                Item.id,
                Item.sku,
                Item.title,
                Item.quantity_available,
                Category.name.label('category_name'),
                Location.name.label('location_name'),
                Item.date_added
            )
            .outerjoin(Category, Item.category_id == Category.id)
            .outerjoin(Location, Item.location_id == Location.id)
            .filter(Item.deleted_at.is_(None))
            .all()
        )

        # Get order info for all items
        item_orders = {}
        for item in items:
            # Get most recent order for this item
            order_info = (
                self.db.query(
                    Order.order_number,
                    Order.order_date
                )
                .join(OrderItem, Order.id == OrderItem.order_id)
                .filter(OrderItem.item_id == item.id)
                .order_by(Order.order_date.desc())
                .first()
            )

            item_orders[item.id] = {
                'order_number': order_info.order_number if order_info else None,
                'order_date': order_info.order_date if order_info else item.date_added
            }

        duplicates = []
        checked = set()

        for i, item1 in enumerate(items):
            for item2 in items[i + 1:]:
                pair_key = tuple(sorted([item1.id, item2.id]))
                if pair_key in checked:
                    continue
                checked.add(pair_key)

                # Simple similarity: check for common words
                words1 = set(item1.title.lower().split())
                words2 = set(item2.title.lower().split())

                if len(words1) == 0 or len(words2) == 0:
                    continue

                common = len(words1 & words2)
                total = len(words1 | words2)
                similarity = common / total if total > 0 else 0

                if similarity >= similarity_threshold:
                    order1 = item_orders.get(item1.id, {})
                    order2 = item_orders.get(item2.id, {})

                    duplicates.append({
                        'item1_id': item1.id,
                        'item1_sku': item1.sku,
                        'item1_title': item1.title,
                        'item1_qty': item1.quantity_available,
                        'item1_category': item1.category_name,
                        'item1_location': item1.location_name,
                        'item1_order_number': order1.get('order_number'),
                        'item1_order_date': order1.get('order_date').isoformat() if order1.get('order_date') else None,
                        'item2_id': item2.id,
                        'item2_sku': item2.sku,
                        'item2_title': item2.title,
                        'item2_qty': item2.quantity_available,
                        'item2_category': item2.category_name,
                        'item2_location': item2.location_name,
                        'item2_order_number': order2.get('order_number'),
                        'item2_order_date': order2.get('order_date').isoformat() if order2.get('order_date') else None,
                        'similarity_score': similarity
                    })

        return sorted(duplicates, key=lambda x: x['similarity_score'], reverse=True)
