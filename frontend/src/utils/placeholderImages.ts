/**
 * Placeholder image utility for items and categories
 *
 * Current: Generates dynamic SVG placeholders based on category
 * Future: Admin UI to upload custom placeholder images for:
 *   - Specific subcategories (e.g., "Electronic Components > Resistors")
 *   - Parent categories (e.g., "Electronic Components")
 *   - Item types/patterns (e.g., all items with "resistor" in title)
 */

// TODO (Sprint 6+): Replace with database-backed custom placeholder URLs
// This will be managed via Admin UI where users can upload images for each category/type

// Color mapping for parent categories (temporary until custom images uploaded)
const CATEGORY_COLORS: Record<string, string> = {
  'Electronic Components': '#3b82f6', // blue
  'Development Boards': '#10b981', // green
  'Cables & Connectors': '#f59e0b', // amber
  'Tools & Equipment': '#ef4444', // red
  'Mechanical Parts': '#6b7280', // gray
  'Power & Batteries': '#8b5cf6', // purple
  'Consumables & Supplies': '#ec4899', // pink
  'Other': '#64748b', // slate
};

// Icon/label mapping for specific subcategories
// TODO: Replace with actual icon images or custom uploaded placeholders
// Using Latin1-safe characters only (btoa limitation)
const SUBCATEGORY_LABELS: Record<string, string> = {
  'Resistors': 'R',
  'Capacitors': 'C',
  'LEDs & Displays': 'LED',
  'Sensors & Modules': 'SNS',
  'Switches & Buttons': 'SW',
  'Connectors & Headers': 'CON',
  'ICs & Microcontrollers': 'IC',
  'Relays & Optocouplers': 'RLY',
  'ESP32 & ESP8266': 'ESP',
  'Arduino Compatible': 'ARD',
  'Jumper Wires & Breadboard': 'WRE',
  'Soldering & Rework': 'TL',
  'Testing & Measurement': 'TST',
  'Power Management': 'PWR',
  'Transistors & Diodes': 'TRS',
  'Batteries & Power': 'BAT',
};

// Escape XML special characters for SVG
function escapeXml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

// Generate a simple SVG placeholder with category icon/text
function generatePlaceholderSVG(categoryName: string, color: string, label?: string): string {
  const displayLabel = escapeXml(label || categoryName.substring(0, 1).toUpperCase());
  const displayName = escapeXml(categoryName.length > 20 ? categoryName.substring(0, 18) + '...' : categoryName);

  const svg = `<svg width="200" height="200" xmlns="http://www.w3.org/2000/svg"><rect width="200" height="200" fill="${color}"/><text x="50%" y="50%" text-anchor="middle" dy=".3em" fill="white" font-family="Arial, sans-serif" font-size="60" font-weight="bold">${displayLabel}</text><text x="50%" y="75%" text-anchor="middle" dy=".3em" fill="white" font-family="Arial, sans-serif" font-size="14" opacity="0.9">${displayName}</text></svg>`;

  try {
    return `data:image/svg+xml;base64,${btoa(svg)}`;
  } catch {
    // Fallback for non-Latin1 characters
    return `data:image/svg+xml;base64,${btoa(unescape(encodeURIComponent(svg)))}`;
  }
}

// Get parent category from full category path
function getParentCategory(category: string): string {
  return category.split(' > ')[0];
}

// Get color for a category
function getCategoryColor(category: string | null): string {
  if (!category) return CATEGORY_COLORS['Other'];

  const parent = getParentCategory(category);
  return CATEGORY_COLORS[parent] || CATEGORY_COLORS['Other'];
}

/**
 * Get placeholder image for a category
 * Returns a data URI for an SVG placeholder
 *
 * Priority:
 * 1. Custom uploaded placeholder (TODO: Sprint 6+)
 * 2. Subcategory-specific icon/label
 * 3. Parent category with initial
 * 4. Generic "No Category"
 */
export function getPlaceholderImage(category: string | null): string {
  if (!category) {
    return generatePlaceholderSVG('No Category', CATEGORY_COLORS['Other']);
  }

  // Get subcategory (part after " > ")
  const parts = category.split(' > ');
  const parent = parts[0];
  const subcategory = parts.length > 1 ? parts[1] : null;
  const color = getCategoryColor(category);

  // Check if we have a specific label for this subcategory
  if (subcategory && SUBCATEGORY_LABELS[subcategory]) {
    return generatePlaceholderSVG(subcategory, color, SUBCATEGORY_LABELS[subcategory]);
  }

  // Fall back to parent category initial
  return generatePlaceholderSVG(parent, color);
}

/**
 * Format currency for display
 */
export function formatCurrency(value: number | undefined): string {
  return value !== undefined ? `$${value.toFixed(2)}` : '$0.00';
}

/**
 * Format percent for display
 */
export function formatPercent(value: number | undefined): string {
  return value !== undefined ? `${value.toFixed(1)}%` : '0.0%';
}
