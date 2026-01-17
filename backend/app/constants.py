"""
Application-wide constants

Centralizes magic numbers and configuration values
to improve maintainability and avoid code duplication.
"""

# ========================================
# Date/Time Constants
# ========================================
DAYS_PER_MONTH = 30  # Approximate days per month for calculations


# ========================================
# Similarity & Matching
# ========================================
SIMILARITY_THRESHOLD_DEFAULT = 0.3  # Default threshold for fuzzy matching/duplicates
SIMILARITY_THRESHOLD_HIGH = 0.7     # High confidence threshold
SIMILARITY_THRESHOLD_LOW = 0.1      # Low confidence threshold


# ========================================
# Pagination & Limits
# ========================================
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


# ========================================
# Stock Management
# ========================================
MIN_STOCK_WARNING = 10  # Default threshold for low stock warnings
