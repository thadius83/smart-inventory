import axios from 'axios';
import toast from 'react-hot-toast';
import {
  Item,
  Category,
  Location,
  Inventory,
  InventoryStats,
  ParseRequest,
  ImportPreview,
  ExecuteImportRequest,
  ExecuteImportResponse,
  StockOperationRequest,
  StockOperationResponse,
  Transaction,
} from '../types';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';
const FRONTEND_API_KEY = import.meta.env.VITE_FRONTEND_API_KEY || '';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000, // 30 second timeout
  headers: {
    'Content-Type': 'application/json',
    ...(FRONTEND_API_KEY && { 'X-Frontend-Key': FRONTEND_API_KEY }),
  },
});

// Response interceptor for global error handling
api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Network error (no response)
    if (!error.response) {
      console.error('[API] Network error:', error.message);
      toast.error('Network error. Please check your connection.');
      return Promise.reject({
        message: 'Network error',
        technical: error.message
      });
    }

    // 401 Unauthorized (auth error)
    if (error.response.status === 401) {
      const data = error.response.data;
      console.error('[API] Auth error:', data);
      toast.error(data.error || 'Authentication failed. Check API configuration.', {
        duration: 5000
      });
      return Promise.reject(data);
    }

    // 503 Service Unavailable (write lock during import)
    if (error.response.status === 503) {
      const data = error.response.data;
      toast.error(data.error || 'System is currently processing. Please try again.', {
        duration: 5000
      });
      return Promise.reject(data);
    }

    // 500 Server Error
    if (error.response.status === 500) {
      const errorId = error.response.data?.error_id;
      console.error('[API] Server error:', errorId, error.response.data);
      toast.error(
        `Server error${errorId ? ` (ID: ${errorId})` : ''}. Please try again.`,
        { duration: 5000 }
      );
      return Promise.reject(error.response.data);
    }

    // Other errors - pass through
    return Promise.reject(error);
  }
);

// Helper function to get full image URL
export const getImageUrl = (path: string): string => {
  // If already an absolute URL (http/https), return as-is
  if (path.startsWith('http://') || path.startsWith('https://')) {
    return path;
  }
  // If path starts with /, return as-is to use Vite proxy in dev
  // In production, this will resolve to the same server
  if (path.startsWith('/')) {
    return path;
  }
  // Otherwise, prepend API base URL
  return `${API_BASE_URL}${path}`;
};

// Items API
export const itemsApi = {
  getAll: async (params?: {
    page?: number;
    page_size?: number;
    search?: string;
    category_id?: number;
    include_subcategories?: boolean;
    storage_container?: string;
    location_id?: number;
    inventory_id?: number;
    sort_by?: string;
  }) => {
    const response = await api.get<{
      items: Item[];
      total: number;
      page: number;
      page_size: number;
      has_more: boolean;
    }>('/api/items', { params });
    return response.data;
  },

  getById: async (id: number) => {
    const response = await api.get<Item>(`/api/items/${id}`);
    return response.data;
  },

  getItemProjects: async (id: number) => {
    const response = await api.get<any>(`/api/items/${id}/projects`);
    return response.data;
  },

  create: async (item: Partial<Item>) => {
    const response = await api.post<Item>('/api/items', item);
    return response.data;
  },

  update: async (id: number, item: Partial<Item>) => {
    const response = await api.put<Item>(`/api/items/${id}`, item);
    return response.data;
  },

  recategorizePreview: async (id: number) => {
    const response = await api.get<any>(`/api/items/${id}/recategorize-preview`);
    return response.data;
  },

  recategorize: async (id: number) => {
    const response = await api.post<any>(`/api/items/${id}/recategorize`);
    return response.data;
  },

  delete: async (id: number) => {
    await api.delete(`/api/items/${id}`);
  },

  getDeleted: async (params?: {
    page?: number;
    page_size?: number;
  }) => {
    const response = await api.get<{ items: Item[] }>('/api/items/deleted', { params });
    return response.data.items;
  },

  restore: async (id: number) => {
    const response = await api.post<Item>(`/api/items/${id}/restore`);
    return response.data;
  },

  permanentDelete: async (id: number) => {
    await api.delete(`/api/items/${id}/permanent`);
  },

  merge: async (sourceId: number, targetId: number) => {
    const response = await api.post<Item>(`/api/items/${sourceId}/merge`, { target_id: targetId });
    return response.data;
  },

  // Image management
  getImages: async (itemId: number) => {
    const response = await api.get(`/api/items/${itemId}/images`);
    return response.data;
  },

  uploadImage: async (itemId: number, file: File, setAsPrimary: boolean = false) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await api.post(
      `/api/items/${itemId}/images?set_as_primary=${setAsPrimary}`,
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      }
    );
    return response.data;
  },

  deleteImage: async (itemId: number, index: number) => {
    await api.delete(`/api/items/${itemId}/images/${index}`);
  },

  setPrimaryImage: async (itemId: number, index: number) => {
    await api.put(`/api/items/${itemId}/images/${index}/primary`);
  },

  reorderImages: async (itemId: number, newOrder: number[]) => {
    await api.post(`/api/items/${itemId}/images/reorder`, { new_order: newOrder });
  },

  addImageUrl: async (itemId: number, imageUrl: string, setAsPrimary: boolean = false) => {
    const response = await api.post(
      `/api/items/${itemId}/images/url`,
      { url: imageUrl, set_as_primary: setAsPrimary }
    );
    return response.data;
  },
};

// Categories API
export const categoriesApi = {
  getAll: async (inventoryId?: number | null) => {
    const params: any = {};
    if (inventoryId) params.inventory_id = inventoryId;
    const response = await api.get<Category[]>('/api/categories', { params });
    return response.data;
  },

  getStats: async (parentOnly: boolean = false, parentId?: number) => {
    const params: any = {};
    if (parentOnly) params.parent_only = true;
    if (parentId !== undefined) params.parent_id = parentId;
    const response = await api.get<Array<Category & { item_count: number }>>('/api/categories/stats', { params });
    return response.data;
  },

  create: async (category: Partial<Category>) => {
    const response = await api.post<Category>('/api/categories', category);
    return response.data;
  },

  update: async (id: number, category: Partial<Category>) => {
    const response = await api.put<Category>(`/api/categories/${id}`, category);
    return response.data;
  },

  delete: async (id: number) => {
    await api.delete(`/api/categories/${id}`);
  },
};

// Locations API
export const locationsApi = {
  getAll: async () => {
    const response = await api.get<Location[]>('/api/locations');
    return response.data;
  },

  getById: async (id: number) => {
    const response = await api.get<Location>(`/api/locations/${id}`);
    return response.data;
  },

  create: async (location: Partial<Location>) => {
    const response = await api.post<Location>('/api/locations', location);
    return response.data;
  },

  update: async (id: number, location: Partial<Location>) => {
    const response = await api.put<Location>(`/api/locations/${id}`, location);
    return response.data;
  },

  delete: async (id: number) => {
    await api.delete(`/api/locations/${id}`);
  },
};

// Inventories API
export const inventoriesApi = {
  getAll: async () => {
    const response = await api.get<Inventory[]>('/api/inventories');
    return response.data;
  },

  getStats: async () => {
    const response = await api.get<InventoryStats[]>('/api/inventories/stats');
    return response.data;
  },

  create: async (inventory: Partial<Inventory>) => {
    const response = await api.post<Inventory>('/api/inventories', inventory);
    return response.data;
  },

  update: async (id: number, inventory: Partial<Inventory>) => {
    const response = await api.put<Inventory>(`/api/inventories/${id}`, inventory);
    return response.data;
  },

  delete: async (id: number) => {
    await api.delete(`/api/inventories/${id}`);
  },
};

// Import API
export const importApi = {
  parse: async (request: ParseRequest) => {
    const response = await api.post<ImportPreview>('/api/import/parse', request);
    return response.data;
  },

  parsePdf: async (formData: FormData) => {
    const response = await api.post<ImportPreview>('/api/import/parse-pdf', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  execute: async (request: ExecuteImportRequest) => {
    const response = await api.post<ExecuteImportResponse>('/api/import/execute', request);
    return response.data;
  },

  health: async () => {
    const response = await api.get('/api/import/health');
    return response.data;
  },
};

// Storage API
export const storageApi = {
  getContainers: async () => {
    const response = await api.get<Array<{ container: string; item_count: number }>>('/api/storage/containers');
    return response.data;
  },

  getAutocomplete: async () => {
    const response = await api.get<string[]>('/api/storage/containers/autocomplete');
    return response.data;
  },
};

// Stock Operations API
export const stockApi = {
  add: async (itemId: number, data: StockOperationRequest): Promise<StockOperationResponse> => {
    const response = await api.post<StockOperationResponse>(`/api/stock/${itemId}/add`, data);
    return response.data;
  },

  remove: async (itemId: number, data: StockOperationRequest): Promise<StockOperationResponse> => {
    const response = await api.post<StockOperationResponse>(`/api/stock/${itemId}/remove`, data);
    return response.data;
  },

  adjust: async (itemId: number, data: StockOperationRequest): Promise<StockOperationResponse> => {
    const response = await api.post<StockOperationResponse>(`/api/stock/${itemId}/adjust`, data);
    return response.data;
  },

  reserve: async (itemId: number, data: StockOperationRequest): Promise<StockOperationResponse> => {
    const response = await api.post<StockOperationResponse>(`/api/stock/${itemId}/reserve`, data);
    return response.data;
  },

  release: async (itemId: number, data: StockOperationRequest): Promise<StockOperationResponse> => {
    const response = await api.post<StockOperationResponse>(`/api/stock/${itemId}/release`, data);
    return response.data;
  },

  transfer: async (itemId: number, data: StockOperationRequest): Promise<StockOperationResponse> => {
    const response = await api.post<StockOperationResponse>(`/api/stock/${itemId}/transfer`, data);
    return response.data;
  },

  getHistory: async (itemId: number, limit = 50, offset = 0): Promise<Transaction[]> => {
    const response = await api.get<Transaction[]>(`/api/stock/${itemId}/history`, {
      params: { limit, offset }
    });
    return response.data;
  },

  getRecentTransactions: async (limit = 50): Promise<Transaction[]> => {
    const response = await api.get<Transaction[]>('/api/stock/transactions/recent', {
      params: { limit }
    });
    return response.data;
  }
};

// Reports API
export const reportsApi = {
  getMostFrequent: async (limit = 20, inventoryId?: number) => {
    const response = await api.get<{ success: boolean; data: any[] }>('/api/reports/most-frequent', {
      params: { limit, inventory_id: inventoryId }
    });
    return response.data.data;
  },

  getDeadStock: async (months = 6, inventoryId?: number) => {
    const response = await api.get<{ success: boolean; data: any[] }>('/api/reports/dead-stock', {
      params: { months, inventory_id: inventoryId }
    });
    return response.data.data;
  },

  getUnclassified: async (inventoryId?: number) => {
    const response = await api.get<{ success: boolean; data: any[] }>('/api/reports/unclassified', {
      params: { inventory_id: inventoryId }
    });
    return response.data.data;
  },

  getPurchasesByPeriod: async (period: 'month' | 'quarter' = 'month', startDate?: string, endDate?: string) => {
    const response = await api.get<{ success: boolean; data: any[] }>('/api/reports/purchases-by-period', {
      params: { period, start_date: startDate, end_date: endDate }
    });
    return response.data.data;
  },

  getAgeDistribution: async (inventoryId?: number) => {
    const response = await api.get<{ success: boolean; data: any }>('/api/reports/age-distribution', {
      params: { inventory_id: inventoryId }
    });
    return response.data.data;
  },

  getLowStock: async (threshold = 10, inventoryId?: number) => {
    const response = await api.get<{ success: boolean; data: any[] }>('/api/reports/low-stock', {
      params: { threshold, inventory_id: inventoryId }
    });
    return response.data.data;
  },

  getInventoryValue: async (inventoryId?: number) => {
    const response = await api.get<{ success: boolean; data: any }>('/api/reports/inventory-value', {
      params: { inventory_id: inventoryId }
    });
    return response.data.data;
  },

  getProjectCosts: async (inventoryId?: number) => {
    const response = await api.get<{ success: boolean; data: any[] }>('/api/reports/project-costs', {
      params: { inventory_id: inventoryId }
    });
    return response.data.data;
  },

  getPriceChanges: async (minChangePercent = 10) => {
    const response = await api.get<{ success: boolean; data: any[] }>('/api/reports/price-changes', {
      params: { min_change_percent: minChangePercent }
    });
    return response.data.data;
  },

  getPotentialDuplicates: async (similarityThreshold = 0.8) => {
    const response = await api.get<{ success: boolean; data: any[] }>('/api/reports/potential-duplicates', {
      params: { similarity_threshold: similarityThreshold }
    });
    return response.data.data;
  },

  getBackorders: async () => {
    const response = await api.get<{ success: boolean; data: any[]; total_backorders: number }>('/api/reports/backorders');
    return response.data.data;
  },

  getReorder: async (inventoryId?: number) => {
    const response = await api.get<{ success: boolean; data: any[] }>('/api/reports/reorder', {
      params: { inventory_id: inventoryId }
    });
    return response.data.data;
  },
};

// AliExpress Bulk Import API
export const aliexpressApi = {
  upload: async (file: File, forceReprocess: boolean = false, enableWriteLock: boolean = true, inventoryId: number = 1) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('force_reprocess', forceReprocess.toString());
    formData.append('enable_write_lock', enableWriteLock.toString());
    formData.append('inventory_id', inventoryId.toString());

    const response = await api.post<{
      success: boolean;
      job_id: string;
      status: string;
      total_items: number;
      items_to_process: number;
      items_skipped: number;
      message: string;
    }>('/api/admin/aliexpress/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    });
    return response.data;
  },

  getStatus: async (jobId: string) => {
    const response = await api.get<{
      job_id: string;
      status: string;
      current_stage: string | null;
      progress_percentage: number;
      items_processed: number;
      total_items: number;
      items_skipped: number;
      items_imported: number;
      items_failed: number;
      created_at: string;
      completed_at: string | null;
      error: string | null;
      force_reprocess: boolean;
      system_locked: boolean;
    }>(`/api/admin/aliexpress/status/${jobId}`);
    return response.data;
  },

  getPreview: async (jobId: string) => {
    const response = await api.get<{
      success: boolean;
      job_id: string;
      preview_data: any;
      message?: string;
    }>(`/api/admin/aliexpress/preview/${jobId}`);
    return response.data;
  },

  execute: async (
    jobId: string,
    selectedIndices: number[] | null = null,
    inventoryId: number = 1,
    itemInventories: Record<number, number> = {},
    itemCategories: Record<number, number | null> = {},
    conflictResolutions: Record<number, 'skip' | 'update' | 'create_new'> = {},
    approvedParents: Array<{ name: string; description: string }> | undefined = undefined
  ) => {
    const response = await api.post<{
      success: boolean;
      job_id: string;
      items_imported: number;
      items_failed: number;
      imported_items: any[];
      failed_items?: any[];
      message: string;
    }>(`/api/admin/aliexpress/execute/${jobId}`, {
      selected_indices: selectedIndices,
      inventory_id: inventoryId,
      item_inventories: itemInventories,
      item_categories: itemCategories,
      conflict_resolutions: conflictResolutions,
      approved_parents: approvedParents
    });
    return response.data;
  },

  cancel: async (jobId: string) => {
    const response = await api.post<{
      success: boolean;
      message: string;
    }>(`/api/admin/aliexpress/cancel/${jobId}`);
    return response.data;
  },

  listJobs: async (limit: number = 20, status?: string) => {
    const response = await api.get<{
      jobs: any[];
      total: number;
    }>('/api/admin/aliexpress/list', {
      params: { limit, status }
    });
    return response.data;
  },

  unlock: async () => {
    const response = await api.post<{
      success: boolean;
      message: string;
      jobs_unlocked: number;
      unlocked_jobs: Array<{
        job_id: string;
        status: string;
        filename: string;
        created_at: string;
      }>;
    }>('/api/admin/aliexpress/unlock');
    return response.data;
  },
};

// Amazon Import API
export const amazonApi = {
  upload: async (formData: FormData) => {
    const response = await api.post<{
      success: boolean;
      job_id: string;
      status: string;
      current_stage?: string;
      progress_percentage?: number;
      items_processed?: number;
      total_items: number;
      items_to_process: number;
      items_skipped: number;
      message: string;
    }>('/api/admin/amazon/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  getStatus: async (jobId: string) => {
    const response = await api.get<{
      job_id: string;
      status: string;
      current_stage: string | null;
      progress_percentage: number;
      items_processed: number;
      total_items: number;
      items_skipped: number;
      items_imported: number;
      items_failed: number;
      created_at: string;
      completed_at: string | null;
      error: string | null;
      force_reprocess: boolean;
      system_locked: boolean;
    }>(`/api/admin/amazon/status/${jobId}`);
    return response.data;
  },

  getPreview: async (jobId: string) => {
    const response = await api.get<{
      success: boolean;
      job_id: string;
      preview_data: any;
    }>(`/api/admin/amazon/preview/${jobId}`);
    return response.data;
  },

  execute: async (jobId: string, request: { items: any[]; conflict_resolutions?: Record<number, 'skip' | 'update' | 'create_new'>; approved_parents?: Array<{name: string; description: string}> }) => {
    const response = await api.post<{
      success: boolean;
      items_created: number;
      items_updated: number;
      items_failed: number;
      errors: string[];
    }>(`/api/admin/amazon/execute/${jobId}`, request);
    return response.data;
  },

  cancel: async (jobId: string) => {
    const response = await api.post<{ success: boolean; message: string }>(`/api/admin/amazon/cancel/${jobId}`);
    return response.data;
  },
};

// Dashboard API
export const dashboardApi = {
  getStats: async () => {
    const response = await api.get<{
      orders: number;
      items: number;
      categories: number;
      total_value: number;
    }>('/api/admin/dashboard/stats');
    return response.data;
  },
};

// Bulk Operations API
export const bulkOperationsApi = {
  moveLocation: async (itemIds: number[], locationId: number, storageContainer?: string) => {
    const response = await api.post('/api/items/bulk/move-location', {
      item_ids: itemIds,
      location_id: locationId,
      storage_container: storageContainer,
    });
    return response.data;
  },

  addTags: async (itemIds: number[], tagNames: string[]) => {
    const response = await api.post('/api/items/bulk/add-tags', {
      item_ids: itemIds,
      tag_names: tagNames,
    });
    return response.data;
  },

  removeTags: async (itemIds: number[], tagNames: string[]) => {
    const response = await api.post('/api/items/bulk/remove-tags', {
      item_ids: itemIds,
      tag_names: tagNames,
    });
    return response.data;
  },

  updateCategory: async (itemIds: number[], categoryId: number) => {
    const response = await api.post('/api/items/bulk/update-category', {
      item_ids: itemIds,
      category_id: categoryId,
    });
    return response.data;
  },

  recategorizePreview: async (params: { item_ids?: number[]; category_id?: number; inventory_id?: number }) => {
    const response = await api.post('/api/items/bulk/recategorize-preview', params);
    return response.data;
  },

  recategorize: async (params: {
    item_ids?: number[];
    category_id?: number;
    inventory_id?: number;
    suggestions?: Array<{
      item_id: number;
      suggested_category: string;
      suggested_subcategory: string;
      confidence?: number;
    }>;
  }) => {
    const response = await api.post('/api/items/bulk/recategorize', params);
    return response.data;
  },

  deleteItems: async (itemIds: number[]) => {
    const response = await api.post('/api/items/bulk/delete', {
      item_ids: itemIds,
    });
    return response.data;
  },

  changeInventory: async (itemIds: number[], inventoryId: number) => {
    const response = await api.post('/api/items/bulk/change-inventory', {
      item_ids: itemIds,
      inventory_id: inventoryId,
    });
    return response.data;
  },

  undo: async (bulkOperationId: number) => {
    const response = await api.post(`/api/items/bulk/undo/${bulkOperationId}`);
    return response.data;
  },

  getHistory: async (limit: number = 10) => {
    const response = await api.get('/api/items/bulk/history', {
      params: { limit },
    });
    return response.data;
  },
};

export default api;
