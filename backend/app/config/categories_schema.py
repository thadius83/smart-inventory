"""
Definitive Category Schema for Inventory System

DYNAMIC CATEGORIZATION SYSTEM (Sprint 12):
- PARENT CATEGORIES: Fixed top-level categories (updated rarely)
- SUBCATEGORIES: Dynamically created by AI based on product types
- The AI chooses a parent category and suggests an appropriate subcategory name
- If the subcategory doesn't exist, it's auto-created (with deduplication)
"""

# Parent categories with descriptions and examples
PARENT_CATEGORIES = {
    "3D Printing": {
        "description": "3D printers, consumables, and related supplies",
        "examples": "Filament (PLA, ABS, PETG), resin, nozzles, build plates, printers"
    },

    "Electronic Components": {
        "description": "Passive and active electronic parts",
        "examples": "Resistors, capacitors, ICs, transistors, diodes, LEDs, sensors, modules"
    },

    "Development Boards": {
        "description": "Microcontroller and SBC development platforms",
        "examples": "Arduino, ESP32, Raspberry Pi, STM32, FPGA boards"
    },

    "Cables & Connectors": {
        "description": "Wires, cables, and connectivity hardware",
        "examples": "USB cables, HDMI, jumper wires, adapters, connectors, headers"
    },

    "Tools & Equipment": {
        "description": "Tools for electronics and mechanical work",
        "examples": "Soldering irons, multimeters, oscilloscopes, pliers, screwdrivers"
    },

    "Power & Batteries": {
        "description": "Power supplies, batteries, and charging equipment",
        "examples": "Li-ion batteries, power adapters, chargers, BMS, solar panels, voltage regulators"
    },

    "Mechanical Parts": {
        "description": "Physical hardware, mounting, and enclosures",
        "examples": "Cases, screws, bolts, standoffs, spacers, heatsinks, fans"
    },

    "Consumables & Supplies": {
        "description": "Consumable materials and supplies",
        "examples": "Solder, flux, thermal paste, labels, tape, cleaning supplies"
    },

    "Networking & Communication": {
        "description": "Network equipment, wireless devices, and communication modules",
        "examples": "Bluetooth adapters, WiFi modules, Ethernet switches, antennas, RF modules"
    },

    "Computer & Accessories": {
        "description": "Computer peripherals, accessories, and components",
        "examples": "USB hubs, keyboards, mice, monitors, storage devices"
    },

    "Digital": {
        "description": "Digital goods and software",
        "examples": "eBooks, software licenses, digital media, subscriptions"
    },

    "Photography & Video": {
        "description": "Camera equipment and accessories",
        "examples": "Cameras, lenses, lighting, tripods, memory cards"
    },

    "Personal Care & Beauty": {
        "description": "Health, beauty, and grooming products",
        "examples": "Skincare, haircare, grooming tools, cosmetics, supplements"
    },

    "Food & Beverages": {
        "description": "Food, drinks, and consumables",
        "examples": "Coffee, tea, snacks, pantry staples, beverages"
    },

    "Toys & Hobbies": {
        "description": "Toys, games, and hobby items",
        "examples": "RC cars, drones, board games, model kits, arts & crafts"
    },

    "Automotive": {
        "description": "Car care and accessories",
        "examples": "Cleaning products, oils, tools, car accessories"
    },

    "Gifts": {
        "description": "Gift items and novelty products",
        "examples": "Tech gifts, home gifts, DIY gifts, novelty items"
    },

    "Kitchen": {
        "description": "Kitchen tools, storage, and cooking gear",
        "examples": "Cookware, utensils, gadgets, appliances, storage containers"
    },

    "Garden": {
        "description": "Gardening tools, supplies, and outdoor care",
        "examples": "Tools, planters, irrigation, seeds, growing supplies"
    },

    "Workshop": {
        "description": "Workshop tools, safety, and organization",
        "examples": "Power tools, hand tools, safety equipment, storage"
    },

    "Other": {
        "description": "Items that don't fit standard categories",
        "examples": "Office supplies, pet products, sports equipment, miscellaneous"
    }
}

# Backward compatibility - CATEGORY_SCHEMA still accessible
CATEGORY_SCHEMA = PARENT_CATEGORIES


def get_parent_categories_list():
    """Get list of parent category names"""
    return list(PARENT_CATEGORIES.keys())


def get_category_list_for_prompt(existing_subcategories=None, db_parent_categories=None):
    """
    Generate formatted category list for AI prompts

    Args:
        existing_subcategories: Dict of {parent_name: [subcategory_names]} from database
        db_parent_categories: Dict of {parent_name: description} from database (user-created parents)

    Returns:
        Formatted string with parent categories and existing subcategories
    """
    lines = ["PARENT CATEGORIES (choose ONE from this list):"]
    lines.append("\nFor each item, you must:")
    lines.append("1. Choose the most appropriate PARENT CATEGORY from the list below")
    lines.append("2. Suggest a specific SUBCATEGORY name that describes the item type")
    lines.append("3. REUSE existing subcategories when possible to maintain consistency")
    lines.append("4. If unsure, use the 'Other' parent category\n")

    # Merge hardcoded and database parent categories
    all_parents = {}

    # Start with hardcoded schema
    for parent, data in PARENT_CATEGORIES.items():
        all_parents[parent] = data

    # Add/override with database parent categories (user-created)
    if db_parent_categories:
        for parent, description in db_parent_categories.items():
            if parent not in all_parents:
                # New user-created parent
                all_parents[parent] = {
                    "description": description or "User-defined category",
                    "examples": "Custom items"
                }

    for parent, data in all_parents.items():
        lines.append(f"\n{parent}:")
        lines.append(f"  Description: {data['description']}")
        lines.append(f"  Examples: {data['examples']}")

        # Include existing subcategories if provided
        if existing_subcategories and parent in existing_subcategories:
            subs = existing_subcategories[parent]
            if subs:
                lines.append(f"  Existing subcategories (PREFER THESE): {', '.join(subs[:10])}")
                if len(subs) > 10:
                    lines.append(f"    ... and {len(subs) - 10} more")

    lines.append("\n\nIMPORTANT:")
    lines.append("- Parent category MUST be from the list above (exact match)")
    lines.append("- Subcategory should be descriptive (e.g., 'Bluetooth Devices', 'WiFi Modules')")
    lines.append("- REUSE existing subcategories when they match the item")
    lines.append("- Keep subcategory names concise and consistent (2-4 words, Title Case)")
    lines.append("- Examples of good subcategory names: 'USB Adapters', 'Battery Chargers', 'WiFi Modules'")

    return "\n".join(lines)


def validate_parent_category(category: str, db=None) -> tuple[bool, str]:
    """
    Validate and normalize parent category

    Args:
        category: Category name to validate
        db: Optional database session to check for user-created parents

    Returns:
        (is_valid, normalized_category)
    """
    category = category.strip()

    # Check exact match in hardcoded schema
    if category in PARENT_CATEGORIES:
        return True, category

    # Try case-insensitive matching in hardcoded schema
    category_lower = category.lower()
    for valid_cat in PARENT_CATEGORIES.keys():
        if valid_cat.lower() == category_lower:
            return True, valid_cat

    # Check database for user-created parent categories
    if db:
        from ..models.category import Category as CategoryModel
        db_parent = db.query(CategoryModel).filter(
            CategoryModel.name == category,
            CategoryModel.parent_id.is_(None)
        ).first()
        if db_parent:
            return True, category

    # Try partial matching in hardcoded schema
    for valid_cat in PARENT_CATEGORIES.keys():
        if category_lower in valid_cat.lower() or valid_cat.lower() in category_lower:
            return True, valid_cat

    # Not found - default to "Other"
    return True, "Other"


def normalize_subcategory(subcategory: str) -> str:
    """
    Normalize subcategory name for consistency

    Args:
        subcategory: Raw subcategory name from AI

    Returns:
        Normalized subcategory name
    """
    # Strip whitespace
    subcategory = subcategory.strip()

    # Strip parent path if AI included it (e.g., "Power & Batteries > Batteries" → "Batteries")
    # Handle cases like "Parent > Subcategory" or "Parent > Parent > Subcategory"
    if ' > ' in subcategory:
        parts = subcategory.split(' > ')
        subcategory = parts[-1].strip()  # Take the last part (actual subcategory)

    # Capitalize first letter of each word (Title Case)
    subcategory = ' '.join(word.capitalize() for word in subcategory.split())

    # Remove common prefixes that AI might add
    prefixes_to_remove = ['Category: ', 'Type: ', 'Subcategory: ', 'Sub: ']
    for prefix in prefixes_to_remove:
        if subcategory.startswith(prefix):
            subcategory = subcategory[len(prefix):].strip()
            subcategory = ' '.join(word.capitalize() for word in subcategory.split())

    # Limit length
    if len(subcategory) > 100:
        subcategory = subcategory[:100].strip()

    return subcategory


def validate_category(category: str, subcategory: str) -> tuple[bool, str, str]:
    """
    Validate and normalize category/subcategory pair

    Args:
        category: Parent category name
        subcategory: Subcategory name

    Returns:
        (is_valid, normalized_category, normalized_subcategory)
    """
    # Validate parent category
    is_valid, normalized_category = validate_parent_category(category)

    # Normalize subcategory
    normalized_subcategory = normalize_subcategory(subcategory)

    # If subcategory is empty, use "General"
    if not normalized_subcategory:
        normalized_subcategory = "General"

    return is_valid, normalized_category, normalized_subcategory


def get_all_categories_flat():
    """
    Get flat list of all category combinations

    Note: This now needs database access to get actual subcategories.
    For schema-only operations, use get_parent_categories_list() instead.
    Returns parent categories only for compatibility.
    """
    return list(PARENT_CATEGORIES.keys())
