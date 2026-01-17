"""
Category Service - Dynamic category management with deduplication

Handles:
- Getting existing subcategories from database
- Finding similar subcategories (fuzzy matching)
- Auto-creating subcategories with deduplication
- Category normalization
"""
import logging
from difflib import SequenceMatcher
from typing import Optional, Dict, List, Tuple
from sqlalchemy.orm import Session
from ..models.category import Category
from ..config.categories_schema import (
    validate_parent_category,
    normalize_subcategory,
    PARENT_CATEGORIES
)

logger = logging.getLogger(__name__)


class CategoryService:
    """Service for managing dynamic categories"""

    def __init__(self, db: Session):
        self.db = db

    def get_parent_categories_map(self) -> Dict[str, str]:
        """
        Get map of parent category names to their descriptions

        Returns:
            Dict of {parent_name: description}
        """
        parent_categories = self.db.query(Category).filter(Category.parent_id.is_(None)).all()

        return {
            cat.name: cat.description or ""
            for cat in parent_categories
        }

    def get_existing_subcategories_map(self) -> Dict[str, List[str]]:
        """
        Get map of parent categories to their existing subcategories

        Returns:
            Dict of {parent_name: [subcategory_names]}
        """
        # Get all categories from database
        all_categories = self.db.query(Category).all()

        # Build parent ID to name mapping
        parent_map = {
            cat.id: cat.name
            for cat in all_categories
            if cat.parent_id is None
        }

        # Build subcategory map
        subcategory_map = {}
        for cat in all_categories:
            if cat.parent_id is not None and cat.parent_id in parent_map:
                parent_name = parent_map[cat.parent_id]
                if parent_name not in subcategory_map:
                    subcategory_map[parent_name] = []

                # Strip parent path if present (backward compatibility)
                # Handle "Parent > Subcategory" → "Subcategory"
                clean_name = cat.name
                if ' > ' in clean_name:
                    clean_name = clean_name.split(' > ')[-1].strip()

                subcategory_map[parent_name].append(clean_name)

        return subcategory_map

    def find_similar_subcategory(
        self,
        parent_category_name: str,
        suggested_subcategory: str,
        threshold: float = 0.85
    ) -> Optional[Tuple[Category, float]]:
        """
        Find existing subcategory with similar name (fuzzy matching)

        Args:
            parent_category_name: Parent category name
            suggested_subcategory: Subcategory name to match against
            threshold: Similarity threshold (0.0-1.0, default 0.85)

        Returns:
            (matching_category, similarity_score) or None if no match
        """
        # Normalize the suggested name
        normalized_suggested = normalize_subcategory(suggested_subcategory).lower()

        # Get parent category from database
        parent = self.db.query(Category).filter(
            Category.name == parent_category_name,
            Category.parent_id.is_(None)
        ).first()

        if not parent:
            logger.warning(f"Parent category not found: {parent_category_name}")
            return None

        # Get existing subcategories for this parent
        existing_subs = self.db.query(Category).filter(
            Category.parent_id == parent.id
        ).all()

        if not existing_subs:
            return None

        # Find best match using sequence matching
        best_match = None
        best_score = 0.0

        for sub in existing_subs:
            normalized_existing = sub.name.lower()

            # Calculate similarity ratio
            score = SequenceMatcher(None, normalized_existing, normalized_suggested).ratio()

            if score > best_score:
                best_score = score
                best_match = sub

        # Return match if above threshold
        if best_score >= threshold:
            logger.info(f"Found similar subcategory: '{suggested_subcategory}' → '{best_match.name}' (similarity: {best_score:.2f})")
            return best_match, best_score

        return None

    def get_or_create_subcategory(
        self,
        parent_category_name: str,
        subcategory_name: str,
        description: Optional[str] = None,
        icon: str = "📦"
    ) -> Tuple[Category, bool]:
        """
        Get existing subcategory or create new one (with deduplication)

        Args:
            parent_category_name: Parent category name
            subcategory_name: Subcategory name
            description: Optional description
            icon: Category icon (default: 📦)

        Returns:
            (category, was_created) - category object and boolean indicating if it was created
        """
        # Validate and normalize parent category (check both hardcoded and database)
        is_valid, normalized_parent = validate_parent_category(parent_category_name, self.db)
        if not is_valid:
            logger.warning(f"Invalid parent category: {parent_category_name}, using 'Other'")
            normalized_parent = "Other"

        # Normalize subcategory name (strip parent path if AI included it)
        # Handle cases like "Parent > Subcategory" or "Parent > Parent > Subcategory"
        if ' > ' in subcategory_name:
            parts = subcategory_name.split(' > ')
            original = subcategory_name
            subcategory_name = parts[-1].strip()
            logger.info(f"Stripped parent path from subcategory: '{original}' → '{subcategory_name}'")

        normalized_subcategory = normalize_subcategory(subcategory_name)

        # Get parent category from database
        parent = self.db.query(Category).filter(
            Category.name == normalized_parent,
            Category.parent_id.is_(None)
        ).first()

        if not parent:
            # Parent doesn't exist - use "Other" as fallback instead of auto-creating
            # (Sprint 12 Phase 2: Parent categories must be pre-approved)
            logger.warning(f"Parent category '{normalized_parent}' not found - using 'Other' as fallback (may need approval)")
            parent = self.db.query(Category).filter(
                Category.name == "Other",
                Category.parent_id.is_(None)
            ).first()

            # If even "Other" doesn't exist, create it as emergency fallback
            if not parent:
                logger.info("Creating 'Other' parent category as emergency fallback")
                parent = Category(
                    name="Other",
                    description="Miscellaneous items",
                    icon="📦",
                    parent_id=None
                )
                self.db.add(parent)
                self.db.flush()  # Get the ID

        # Check for exact match first
        exact_match = self.db.query(Category).filter(
            Category.name == normalized_subcategory,
            Category.parent_id == parent.id
        ).first()

        if exact_match:
            logger.debug(f"Found exact subcategory match: {normalized_subcategory}")
            return exact_match, False

        # Check for similar subcategory (fuzzy matching)
        similar_match = self.find_similar_subcategory(
            normalized_parent,
            normalized_subcategory,
            threshold=0.85
        )

        if similar_match:
            existing_cat, similarity = similar_match
            logger.info(f"Reusing similar subcategory: '{normalized_subcategory}' → '{existing_cat.name}' (similarity: {similarity:.2f})")
            return existing_cat, False

        # No match found - create new subcategory
        logger.info(f"Creating new subcategory: {normalized_parent} > {normalized_subcategory}")
        new_subcategory = Category(
            name=normalized_subcategory,
            description=description or f"{normalized_subcategory} items",
            icon=icon,
            parent_id=parent.id
        )
        self.db.add(new_subcategory)
        self.db.flush()

        return new_subcategory, True

    def get_category_by_names(
        self,
        parent_name: str,
        subcategory_name: str
    ) -> Optional[Category]:
        """
        Get category by parent and subcategory names

        Args:
            parent_name: Parent category name
            subcategory_name: Subcategory name

        Returns:
            Category object or None if not found
        """
        # Normalize names
        is_valid, normalized_parent = validate_parent_category(parent_name)
        normalized_subcategory = normalize_subcategory(subcategory_name)

        # Get parent
        parent = self.db.query(Category).filter(
            Category.name == normalized_parent,
            Category.parent_id.is_(None)
        ).first()

        if not parent:
            return None

        # Get subcategory
        subcategory = self.db.query(Category).filter(
            Category.name == normalized_subcategory,
            Category.parent_id == parent.id
        ).first()

        return subcategory

    def get_full_category_path(self, category: Category) -> str:
        """
        Get full category path (e.g., "Power & Batteries > Battery Chargers")

        Args:
            category: Category object

        Returns:
            Full category path string
        """
        if category.parent_id is None:
            return category.name

        # If category name already contains parent path (legacy data), just return it
        if ' > ' in category.name:
            return category.name

        parent = self.db.query(Category).filter(Category.id == category.parent_id).first()
        if parent:
            return f"{parent.name} > {category.name}"

        return category.name
