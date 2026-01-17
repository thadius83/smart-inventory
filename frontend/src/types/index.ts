export interface Item {
  id: number;
  sku: string;
  title: string;
  barcode?: string;
  product_url?: string;
  category_id?: number;
  category_name?: string;
  quantity_total: number;
  quantity_available: number;
  quantity_used: number;
  quantity_reserved: number;
  low_stock_threshold?: number;
  location_id?: number;
  location_name?: string;
  location_notes?: string;
  storage_container?: string;
  inventory_id?: number;
  cost_per_unit: number;
  currency: string;
  condition: string;
  tags?: string;
  usage_notes?: string;
  comments?: string;
  ai_category?: string;
  ai_subcategory?: string;
  ai_confidence?: string;
  specifications: Record<string, any>;
  images: any[];
  date_added: string;
  created_at: string;
  updated_at: string;
  deleted_at?: string;
  order_items?: Array<{
    id: number;
    order_id: number;
    quantity_ordered: number;
    quantity_received: number;
    price_per_unit: number;
  }>;
}

export interface Category {
  id: number;
  name: string;
  parent_id?: number;
  description?: string;
  item_count: number;
  inventory_id?: number;
  icon?: string;
  color?: string;
}

export interface Location {
  id: number;
  name: string;
  description?: string;
}

export interface Inventory {
  id: number;
  name: string;
  description?: string;
  icon?: string;
  color?: string;
  is_default: boolean;
  created_at: string;
}

export interface InventoryStats extends Inventory {
  item_count: number;
  category_count: number;
  total_value: number;
}

export interface ParseRequest {
  text: string;
  source: string;
}

export interface DuplicateMatch {
  existing_item_id: number;
  existing_sku: string;
  existing_title: string;
  match_confidence: string;
  match_reason: string;
}

export interface ImportPreviewItem {
  title: string;
  sku?: string;
  quantity: number;
  price_per_unit: number;
  category: string;
  subcategory: string;
  attributes?: string;
  tags: string[];
  suggested_location?: string;
  order_id?: string;
  supplier?: string;
  product_url?: string;
  image_url?: string;
  product_id?: string;
  order_date?: string;
  duplicate?: DuplicateMatch;
  will_import: boolean;
}

export interface SuggestedParentCategory {
  name: string;
  description: string;
  items_count: number;
}

export interface ImportPreview {
  order_info: {
    order_number?: string;
    order_date?: string;
    supplier?: string;
    total_cost?: number;
    currency?: string;
    status?: string;
  };
  items: ImportPreviewItem[];
  total_items: number;
  duplicate_count: number;
  new_items_count: number;
  suggested_new_parents?: SuggestedParentCategory[];
  success: boolean;
  error?: string;
  error_type?: string;  // token_limit_exceeded, validation_error, invalid_json, etc.
  diagnostics?: {
    model?: string;
    max_tokens?: number;
    tokens_used?: number;
    tokens_limit?: number;
    duration?: number;
    finish_reason?: string;
  };
}

export interface ApprovedParentCategory {
  name: string;
  description: string;
}

export interface ExecuteImportRequest {
  order_info: any;
  items: ImportPreviewItem[];
  selected_indices?: number[] | null;
  conflict_resolutions?: { [key: number]: 'skip' | 'update' | 'create_new' };
  inventory_id?: number;
  item_inventories?: Record<number, number>;
  approved_parents?: ApprovedParentCategory[];
}

export interface ExecuteImportResponse {
  success: boolean;
  imported_count: number;
  imported_items: Array<{
    id: number;
    title: string;
    sku: string;
  }>;
  order_id?: number;
  error?: string;
}

export interface StockOperationRequest {
  quantity?: number;
  reason?: string;
  notes?: string;
  project_id?: number;  // For reserve
  to_location_id?: number;  // For transfer
  quantity_change?: number;  // For adjust
}

export interface StockOperationResponse {
  success: boolean;
  message: string;
  item: Item;
  transaction: Transaction;
  warnings: ValidationWarning[];
}

export interface ValidationWarning {
  type: 'negative_stock' | 'large_change' | 'low_stock';
  message: string;
  severity: 'warning' | 'error';
}

export interface Transaction {
  id: number;
  item_id: number;
  item_title?: string;
  item_sku?: string;
  transaction_type: 'add' | 'remove' | 'adjust' | 'reserve' | 'release' | 'transfer';
  quantity_change: number;
  quantity_before: number;
  quantity_after: number;
  reason?: string;
  notes?: string;
  reference_id?: number;
  reference_type?: string;
  location_from_id?: number;
  location_to_id?: number;
  user?: string;
  created_at: string;
}

export interface Setting {
  id: number;
  key: string;
  value: string | null;
  value_type: 'string' | 'integer' | 'float' | 'boolean';
  is_sensitive: boolean;
  category: string | null;
  description: string | null;
  source?: 'database' | 'environment' | 'default';
  created_at: string;
  updated_at: string;
}

export interface SettingGroup {
  category: string;
  settings: Setting[];
}

export interface Project {
  id: number;
  name: string;
  description?: string;
  status: 'planning' | 'in_progress' | 'completed' | 'on_hold' | 'cancelled';
  created_at: string;
  started_at?: string;
  completed_at?: string;
  estimated_cost?: number;
  actual_cost?: number;
  notes?: string;
  tags_text?: string;
  bom_item_count?: number;
  total_needed?: number;
  total_allocated?: number;
  total_used?: number;
}

export interface BOMItem {
  id: number;
  project_id: number;
  item_id?: number;
  item_title?: string;
  item_sku?: string;
  item_category?: string;
  item_location?: string;
  item_quantity_available?: number;
  item_quantity_reserved?: number;
  item_cost_per_unit?: number;
  quantity_needed: number;
  quantity_allocated: number;
  quantity_used: number;
  estimated_cost_per_unit?: number;
  notes?: string;
  is_optional: boolean;
  category?: string;
  created_at: string;
}

export interface ProjectWithBOM extends Project {
  bom_items: BOMItem[];
}
