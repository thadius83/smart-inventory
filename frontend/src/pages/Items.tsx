import React, { useState, useEffect } from 'react';
import { useSearchParams, useNavigate, Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { itemsApi, locationsApi, categoriesApi, inventoriesApi, getImageUrl, bulkOperationsApi } from '../services/api';
import { Item, Location, Category, Inventory } from '../types';
import { getPlaceholderImage } from '../utils/placeholderImages';
import LoadingSkeleton from '../components/LoadingSkeleton';
import BulkOperationModal from '../components/BulkOperationModal';
import ItemDetailModal from '../components/ItemDetailModal';
import ItemFilters from '../components/ItemFilters';
import BulkActionBar from '../components/BulkActionBar';

// Helper function to get primary image or first image
const getPrimaryImageUrl = (item: Item): string => {
  if (!item.images || item.images.length === 0) {
    return getPlaceholderImage(item.category_name || null);
  }

  // Find primary image
  const primaryImage = item.images.find((img: any) => img.is_primary);
  const imageToUse = primaryImage || item.images[0];

  return getImageUrl(imageToUse.thumbnail || imageToUse.url);
};

const Items: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const categoryId = searchParams.get('category_id');
  const includeSubcategories = searchParams.get('include_subcategories') === 'true';
  const storageContainer = searchParams.get('storage_container');
  const locationId = searchParams.get('location_id');
  const inventoryId = searchParams.get('inventory_id');
  const urlSearch = searchParams.get('search');
  const urlSortBy = searchParams.get('sort_by');
  const itemId = searchParams.get('id'); // Item ID from search click

  const [items, setItems] = useState<Item[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState(urlSearch || '');
  const [sortBy, setSortBy] = useState(urlSortBy || 'newest');
  const [page, setPage] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [totalCount, setTotalCount] = useState(0);
  const [selectedItem, setSelectedItem] = useState<Item | null>(null);
  const [locations, setLocations] = useState<Location[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [inventories, setInventories] = useState<Inventory[]>([]);
  const [filterCategoryName, setFilterCategoryName] = useState<string | null>(null);
  const [subcategories, setSubcategories] = useState<Array<Category & { item_count: number }>>([]);
  const [isParentCategory, setIsParentCategory] = useState(false);
  const [suggestions, setSuggestions] = useState<Item[]>([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [searchInputFocused, setSearchInputFocused] = useState(false);
  const [pageSize, setPageSize] = useState(20);

  // Bulk selection state
  const [selectedItems, setSelectedItems] = useState<Set<number>>(new Set());
  const [bulkActionBarVisible, setBulkActionBarVisible] = useState(false);
  const [bulkModalOpen, setBulkModalOpen] = useState(false);
  const [bulkOperationType, setBulkOperationType] = useState<'move-location' | 'add-tags' | 'remove-tags' | 'update-category' | 'recategorize' | 'change-inventory' | 'delete' | null>(null);

  // Sync search state with URL params when URL changes
  useEffect(() => {
    setSearch(urlSearch || '');
  }, [urlSearch]);

  useEffect(() => {
    loadItems();
  }, [page, search, categoryId, includeSubcategories, storageContainer, locationId, inventoryId, sortBy, pageSize]);

  // ESC key to close modals
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (selectedItem) setSelectedItem(null);
        if (bulkModalOpen) setBulkModalOpen(false);
      }
    };

    window.addEventListener('keydown', handleEscape);
    return () => window.removeEventListener('keydown', handleEscape);
  }, [selectedItem, bulkModalOpen]);

  useEffect(() => {
    // Load locations and inventories on mount
    const loadData = async () => {
      try {
        const [locs, invs] = await Promise.all([
          locationsApi.getAll(),
          inventoriesApi.getAll()
        ]);
        setLocations(locs);
        setInventories(invs);
      } catch (error) {
        console.error('Failed to load filter data:', error);
      }
    };
    loadData();
  }, []);

  const loadItems = async () => {
    setLoading(true);
    try {
      // Always reload categories based on current inventory filter
      // This ensures categories update when inventory selection changes
      const allCategories = await categoriesApi.getAll(inventoryId ? Number(inventoryId) : null);
      setCategories(allCategories);

      // Check if viewing a parent category - auto-enable include_subcategories
      if (categoryId && !includeSubcategories) {
        const currentCategory = allCategories.find((c) => c.id === parseInt(categoryId));

        // If this is a parent category (has no parent_id), automatically include subcategories
        if (currentCategory && !currentCategory.parent_id) {
          // Redirect to include subcategories
          const params = new URLSearchParams(searchParams);
          params.set('include_subcategories', 'true');
          navigate(`/items?${params.toString()}`, { replace: true });
          return;
        }
      }

      // Normal item loading
      setIsParentCategory(false);
      const result = await itemsApi.getAll({
        page: page + 1,  // Backend uses 1-indexed pages
        page_size: pageSize,
        search: search || undefined,
        category_id: categoryId ? parseInt(categoryId) : undefined,
        include_subcategories: includeSubcategories,
        storage_container: storageContainer || undefined,
        location_id: locationId ? parseInt(locationId) : undefined,
        inventory_id: inventoryId ? parseInt(inventoryId) : undefined,
        sort_by: sortBy,
      });
      setItems(result.items);
      setHasMore(result.has_more);
      setTotalCount(result.total);

      // Set category name for filter badge
      if (categoryId) {
        const cat = allCategories.find((c) => c.id === parseInt(categoryId));
        setFilterCategoryName(cat?.name || null);
      } else {
        setFilterCategoryName(null);
      }
    } catch (error) {
      console.error('Failed to load items:', error);
    } finally {
      setLoading(false);
    }
  };

  // Fetch search suggestions
  const fetchSuggestions = async (query: string) => {
    if (query.length < 2) {
      setSuggestions([]);
      setShowSuggestions(false);
      return;
    }

    try {
      const result = await itemsApi.getAll({
        search: query,
        page_size: 8,
      });
      setSuggestions(result.items);
      setShowSuggestions(true);
    } catch (error) {
      console.error('Failed to fetch suggestions:', error);
    }
  };

  // Debounced search handler - only show suggestions when input is focused
  useEffect(() => {
    const timer = setTimeout(() => {
      if (search && search.length >= 2 && searchInputFocused) {
        fetchSuggestions(search);
      } else {
        setSuggestions([]);
        setShowSuggestions(false);
      }
    }, 300);

    return () => clearTimeout(timer);
  }, [search, searchInputFocused]);

  // Close suggestions when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as HTMLElement;
      if (!target.closest('.search-autocomplete')) {
        setShowSuggestions(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearch(e.target.value);
    setPage(0); // Reset to first page on search
  };

  const handleSuggestionClick = (item: Item) => {
    setShowSuggestions(false);
    setSelectedItem(item); // Open item detail modal
  };

  // Handle item ID from URL (from search click)
  useEffect(() => {
    if (itemId) {
      itemsApi.getById(parseInt(itemId)).then(item => {
        setSelectedItem(item);
        // Remove id from URL after opening
        const params = new URLSearchParams(searchParams);
        params.delete('id');
        setSearchParams(params);
      }).catch(error => {
        console.error('Failed to load item:', error);
      });
    }
  }, [itemId]);


  // Bulk selection handlers
  const toggleItemSelection = (itemId: number) => {
    const newSelected = new Set(selectedItems);
    if (newSelected.has(itemId)) {
      newSelected.delete(itemId);
    } else {
      newSelected.add(itemId);
    }
    setSelectedItems(newSelected);
    setBulkActionBarVisible(newSelected.size > 0);
  };

  const selectAll = () => {
    const allIds = new Set(items.map(item => item.id));
    setSelectedItems(allIds);
    setBulkActionBarVisible(true);
  };

  const clearSelection = () => {
    setSelectedItems(new Set());
    setBulkActionBarVisible(false);
  };

  const handleBulkAction = (action: string) => {
    if (!action) return;
    setBulkOperationType(action as 'move-location' | 'add-tags' | 'remove-tags' | 'update-category' | 'recategorize' | 'change-inventory' | 'delete');
    setBulkModalOpen(true);
  };

  const handleBulkConfirm = async (params: any) => {
    try {
      const itemIds = Array.from(selectedItems);
      let result;

      switch (bulkOperationType) {
        case 'move-location':
          result = await bulkOperationsApi.moveLocation(
            itemIds,
            params.location_id,
            params.storage_container
          );
          break;

        case 'add-tags':
          result = await bulkOperationsApi.addTags(itemIds, params.tag_names);
          break;

        case 'remove-tags':
          result = await bulkOperationsApi.removeTags(itemIds, params.tag_names);
          break;

        case 'update-category':
          result = await bulkOperationsApi.updateCategory(itemIds, params.category_id);
          break;

        case 'recategorize':
          // New unified recategorize with suggestions from preview
          if (!params.item_ids || params.item_ids.length === 0) {
            result = {
              success_count: 0,
              failed_count: 0,
              message: 'No items selected'
            };
            break;
          }

          console.log('[Items.tsx] Calling recategorize API with:', params);
          result = await bulkOperationsApi.recategorize({
            item_ids: params.item_ids,
            suggestions: params.suggestions
          });
          break;

        case 'change-inventory':
          result = await bulkOperationsApi.changeInventory(itemIds, params.inventory_id);
          break;

        case 'delete':
          result = await bulkOperationsApi.deleteItems(itemIds);
          break;

        default:
          console.error('Unknown bulk operation type:', bulkOperationType);
          return;
      }

      console.log('Bulk operation result:', result);

      // Close modal and clear selection
      setBulkModalOpen(false);
      clearSelection();

      // Refresh items list
      await loadItems();

      // Show success toast with undo button
      const operationName = bulkOperationType?.replace('-', ' ').replace(/\b\w/g, l => l.toUpperCase());

      toast.success(
        (t) => (
          <div className="flex items-center gap-3">
            <span className="flex-1">
              {operationName}: {result.success_count} items updated
            </span>
            <button
              onClick={() => handleUndo(result.bulk_operation_id, t.id)}
              className="px-3 py-1 bg-white text-gray-900 rounded hover:bg-gray-100 font-medium text-sm"
            >
              Undo
            </button>
            <button
              onClick={() => toast.dismiss(t.id)}
              className="ml-1 text-white hover:text-gray-200"
              title="Dismiss"
            >
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        ),
        {
          duration: 10000,
          style: {
            background: '#10b981',
            color: '#fff',
            minWidth: '400px',
          },
        }
      );

    } catch (error: any) {
      console.error('Bulk operation failed:', error);
      toast.error(
        `Error: ${error.response?.data?.detail || error.message || 'Bulk operation failed'}`
      );
    }
  };

  const handleBulkCancel = () => {
    setBulkModalOpen(false);
  };

  const handleUndo = async (bulkOperationId: number, toastId: string) => {
    try {
      toast.loading('Undoing operation...', { id: toastId });

      const result = await bulkOperationsApi.undo(bulkOperationId);

      toast.success(`Undone! ${result.success_count} items restored.`, { id: toastId });

      // Refresh items list
      await loadItems();
    } catch (error: any) {
      console.error('Undo failed:', error);
      toast.error(
        `Undo failed: ${error.response?.data?.detail || error.message || 'Unknown error'}`,
        { id: toastId }
      );
    }
  };

  return (
    <div className="px-4 py-6">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-gray-900 dark:text-white">Items</h2>
        <p className="mt-1 text-sm text-gray-600 dark:text-gray-400">Browse and search your inventory</p>
      </div>

      {/* Breadcrumb Navigation */}
      {(categoryId || storageContainer) && (
        <nav className="flex mb-4 overflow-x-auto" aria-label="Breadcrumb">
          <ol className="flex items-center space-x-2 text-sm whitespace-nowrap">
            <li>
              <Link to="/" className="text-gray-400 dark:text-gray-500 hover:text-gray-500 dark:hover:text-gray-400">
                Home
              </Link>
            </li>
            {filterCategoryName && (
              <>
                <li className="text-gray-400 dark:text-gray-500">/</li>
                <li className="text-gray-900 dark:text-white font-medium">
                  {filterCategoryName}
                  {includeSubcategories && <span className="hidden sm:inline"> (including subcategories)</span>}
                </li>
              </>
            )}
            {storageContainer && (
              <>
                <li className="text-gray-400 dark:text-gray-500">/</li>
                <li className="text-gray-900 dark:text-white font-medium">
                  📦 {storageContainer}
                </li>
              </>
            )}
          </ol>
        </nav>
      )}

      {/* Filter Section */}
      <ItemFilters
        locations={locations}
        categories={categories}
        inventories={inventories}
        sortBy={sortBy}
        onSortByChange={setSortBy}
        onPageReset={() => setPage(0)}
      />

      {/* Search Bar */}
      <div className="mb-6">
        <div className="relative search-autocomplete">
          <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
            <svg className="h-5 w-5 text-gray-400 dark:text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
          </div>
          <input
            type="text"
            value={search}
            onChange={handleSearchChange}
            onFocus={() => setSearchInputFocused(true)}
            onBlur={() => {
              // Delay hiding suggestions to allow click on suggestion
              setTimeout(() => setSearchInputFocused(false), 200);
            }}
            placeholder="Search by title, SKU, part number, tags, category..."
            className="block w-full pl-10 pr-10 py-3 sm:py-2.5 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white placeholder-gray-400 dark:placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 text-base min-h-[44px] sm:min-h-0"
          />
          {search && (
            <button
              onClick={() => {
                setSearch('');
                setPage(0);
                setSuggestions([]);
                setShowSuggestions(false);
              }}
              className="absolute inset-y-0 right-0 pr-3 flex items-center text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-gray-400"
            >
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          )}

          {/* Autocomplete Suggestions Dropdown */}
          {showSuggestions && suggestions.length > 0 && (
            <div className="absolute z-10 mt-1 w-full bg-gray-50 dark:bg-gray-900 shadow-xl rounded-md border-2 border-indigo-300 dark:border-indigo-600 max-h-96 overflow-auto">
              {suggestions.map((item) => (
                <div
                  key={item.id}
                  onClick={() => handleSuggestionClick(item)}
                  className="px-4 py-3 hover:bg-gray-100 dark:hover:bg-gray-700 cursor-pointer border-b border-gray-200 dark:border-gray-700 last:border-b-0"
                >
                  <div className="flex items-start gap-3">
                    <img
                      src={getPrimaryImageUrl(item)}
                      alt={item.title}
                      className="w-12 h-12 object-cover rounded flex-shrink-0"
                      onError={(e) => { e.currentTarget.src = getPlaceholderImage(item.category_name || null); }}
                    />
                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-medium text-gray-900 dark:text-white truncate">{item.title}</div>
                      <div className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                        SKU: {item.sku} • {item.quantity_available} in stock
                      </div>
                      {item.tags && (
                        <div className="flex flex-wrap gap-1 mt-1">
                          {item.tags.split(',').slice(0, 3).map((tag, idx) => (
                            <span key={idx} className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
                              {tag.trim()}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Search Results Count / Help Text with Page Size Selector */}
        <div className="mt-2 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div className="flex-1">
            {!loading && search && (
              <div className="text-sm text-gray-600 dark:text-gray-400">
                Found {totalCount} {totalCount === 1 ? 'item' : 'items'}
              </div>
            )}
            {!search && !categoryId && !storageContainer && (
              <div className="text-xs text-gray-500 dark:text-gray-400">
                Try searching: "esp32", "smd", "3.3v"
              </div>
            )}
          </div>
          <div className="flex items-center gap-2 self-start sm:self-auto">
            <label htmlFor="pageSizeTop" className="text-xs text-gray-600 dark:text-gray-400 whitespace-nowrap">
              Show:
            </label>
            <select
              id="pageSizeTop"
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(0);
              }}
              className="px-3 py-2 sm:px-2 sm:py-1 text-sm sm:text-xs border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 focus:ring-indigo-500 focus:border-indigo-500 min-h-[44px] sm:min-h-0"
            >
              <option value={20}>20</option>
              <option value={25}>25</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
            </select>
          </div>
        </div>
      </div>

      {/* Filter Badges */}
      {(filterCategoryName || storageContainer) && (
        <div className="mb-4 flex items-center gap-2">
          <span className="text-sm text-gray-600 dark:text-gray-400">Filtered by:</span>
          {filterCategoryName && (
            <div className="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-200">
              Category: {filterCategoryName}
              <button
                onClick={() => navigate(`/items${storageContainer ? `?storage_container=${storageContainer}` : ''}`)}
                className="ml-2 inline-flex items-center hover:text-blue-900 dark:hover:text-blue-100"
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          )}
          {storageContainer && (
            <div className="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-green-100 dark:bg-green-900 text-green-800 dark:text-green-200">
              📦 {storageContainer}
              <button
                onClick={() => navigate(`/items${categoryId ? `?category_id=${categoryId}` : ''}`)}
                className="ml-2 inline-flex items-center hover:text-green-900 dark:hover:text-green-100"
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          )}
        </div>
      )}

      {/* Subcategory Grid View (for parent categories) */}
      {isParentCategory ? (
        <div>
          <div className="mb-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <h3 className="text-lg font-medium text-gray-900 dark:text-white">
              Browse {filterCategoryName}
            </h3>
            <Link
              to={`/items?category_id=${categoryId}&include_subcategories=true`}
              className="inline-flex items-center justify-center px-4 py-3 sm:py-2 border border-transparent text-sm font-medium rounded-md text-white bg-indigo-600 dark:bg-indigo-700 hover:bg-indigo-700 dark:hover:bg-indigo-600 min-h-[44px] sm:min-h-0"
            >
              View All {subcategories.reduce((sum, cat) => sum + cat.item_count, 0)} Items
            </Link>
          </div>

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {subcategories.map((subcat) => (
              <Link
                key={subcat.id}
                to={`/items?category_id=${subcat.id}`}
                className="relative rounded-lg border-2 border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-4 hover:border-indigo-500 dark:hover:border-indigo-400 hover:shadow-md transition-all"
              >
                <div className="flex flex-col items-center text-center">
                  <div className="text-2xl mb-2">📁</div>
                  <h4 className="text-sm font-semibold text-gray-900 dark:text-white mb-1">
                    {subcat.name}
                  </h4>
                  <div className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-indigo-100 dark:bg-indigo-900 text-indigo-800 dark:text-indigo-200">
                    {subcat.item_count} items
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </div>
      ) : (
        <>
          {/* Items List */}
          {loading ? (
            <LoadingSkeleton type="list" rows={8} />
          ) : items.length === 0 ? (
        <div className="text-center py-12">
          <svg className="mx-auto h-12 w-12 text-gray-400 dark:text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4" />
          </svg>
          <h3 className="mt-2 text-sm font-medium text-gray-900 dark:text-white">No items found</h3>
          <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
            {search ? 'Try adjusting your search' : 'Get started by importing items'}
          </p>
        </div>
      ) : (
        <div className="bg-white dark:bg-gray-800 shadow overflow-hidden sm:rounded-md">
          <ul className="divide-y divide-gray-200 dark:divide-gray-700">
            {items.map((item) => (
              <li key={item.id}>
                <div className="px-3 py-3 sm:px-6 sm:py-4 hover:bg-gray-50 dark:hover:bg-gray-700 cursor-pointer" onClick={() => setSelectedItem(item)}>
                  <div className="flex items-start gap-3 sm:gap-4">
                    {/* Checkbox - larger touch target on mobile */}
                    <div className="flex items-center pt-1">
                      <input
                        type="checkbox"
                        checked={selectedItems.has(item.id)}
                        onChange={() => toggleItemSelection(item.id)}
                        onClick={(e) => e.stopPropagation()}
                        className="h-5 w-5 sm:h-4 sm:w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 dark:border-gray-600 rounded cursor-pointer"
                      />
                    </div>

                    {/* Image - larger on mobile for easier viewing */}
                    <img
                      src={getPrimaryImageUrl(item)}
                      alt={item.title}
                      className="w-20 h-20 sm:w-16 sm:h-16 object-cover rounded flex-shrink-0"
                      onError={(e) => { e.currentTarget.src = getPlaceholderImage(item.category_name || null); }}
                    />

                    {/* Content */}
                    <div className="flex-1 min-w-0">
                      {/* Title and stock badge in row on desktop, stacked on mobile */}
                      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2">
                        <h3 className="text-base sm:text-sm font-medium text-indigo-600 dark:text-indigo-400 line-clamp-2 sm:line-clamp-1">{item.title}</h3>
                        <span
                          className={`self-start inline-flex items-center px-3 py-1 sm:px-2.5 sm:py-0.5 rounded-full text-xs font-medium whitespace-nowrap ${
                            item.quantity_available > 0
                              ? 'bg-green-100 dark:bg-green-900 text-green-800 dark:text-green-200'
                              : 'bg-red-100 dark:bg-red-900 text-red-800 dark:text-red-200'
                          }`}
                        >
                          {item.quantity_available > 0 ? 'In Stock' : 'Out of Stock'}
                        </span>
                      </div>

                      {/* Primary info - always visible */}
                      <div className="mt-2 flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-0 text-sm text-gray-500 dark:text-gray-400">
                        <span className="truncate">SKU: {item.sku}</span>
                        <span className="hidden sm:inline mx-2">•</span>
                        <span className="font-medium">Qty: {item.quantity_available}/{item.quantity_total}</span>
                        <span className="hidden sm:inline mx-2">•</span>
                        <span className="hidden sm:inline">Cost: {item.currency} ${item.cost_per_unit.toFixed(2)}</span>
                      </div>

                      {/* Secondary info - simplified on mobile */}
                      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-gray-500 dark:text-gray-400">
                        {(item.category_name || item.ai_category) && (
                          <span className="truncate">
                            <span className="hidden sm:inline">Category: </span>
                            {item.category_name || item.ai_category}{item.ai_subcategory && !item.category_name && ` > ${item.ai_subcategory}`}
                          </span>
                        )}
                        {item.storage_container && (
                          <span className="truncate">📦 {item.storage_container}</span>
                        )}
                        {item.product_url && (
                          <a
                            href={item.product_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300 underline"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <span className="hidden sm:inline">View Original →</span>
                            <span className="sm:hidden">Link →</span>
                          </a>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Pagination */}
      {!loading && items.length > 0 && (
        <div className="mt-6 flex flex-col sm:flex-row justify-between items-center gap-4">
          {/* Navigation buttons */}
          <div className="flex items-center gap-3 w-full sm:w-auto">
            <button
              onClick={() => setPage(Math.max(0, page - 1))}
              disabled={page === 0}
              className="flex-1 sm:flex-initial inline-flex items-center justify-center px-6 py-3 sm:px-4 sm:py-2 border border-gray-300 dark:border-gray-600 text-sm font-medium rounded-md text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-800 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:bg-gray-100 dark:disabled:bg-gray-700 disabled:cursor-not-allowed min-h-[44px] sm:min-h-0"
            >
              Previous
            </button>
            <span className="text-sm font-medium text-gray-700 dark:text-gray-300 whitespace-nowrap">
              Page {page + 1}
            </span>
            <button
              onClick={() => setPage(page + 1)}
              disabled={!hasMore}
              className="flex-1 sm:flex-initial inline-flex items-center justify-center px-6 py-3 sm:px-4 sm:py-2 border border-gray-300 dark:border-gray-600 text-sm font-medium rounded-md text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-800 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:bg-gray-100 dark:disabled:bg-gray-700 disabled:cursor-not-allowed min-h-[44px] sm:min-h-0"
            >
              Next
            </button>
          </div>

          {/* Page size selector - hidden on mobile (available at top) */}
          <div className="hidden sm:flex items-center gap-2">
            <label htmlFor="pageSize" className="text-sm text-gray-700 dark:text-gray-300">
              Show:
            </label>
            <select
              id="pageSize"
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(0);
              }}
              className="px-2 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 focus:ring-indigo-500 focus:border-indigo-500"
            >
              <option value={20}>20</option>
              <option value={25}>25</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
            </select>
          </div>
        </div>
      )}
        </>
      )}

      {/* Item Detail Modal */}
      {selectedItem && (
        <ItemDetailModal
          item={selectedItem}
          onClose={() => setSelectedItem(null)}
          onUpdate={loadItems}
        />
      )}

      {/* Bulk Action Bar */}
      {bulkActionBarVisible && (
        <BulkActionBar
          selectedCount={selectedItems.size}
          totalCount={items.length}
          onSelectAll={selectAll}
          onClearSelection={clearSelection}
          onAction={handleBulkAction}
        />
      )}

      {/* Bulk Operation Modal */}
      {bulkModalOpen && bulkOperationType && (
        <BulkOperationModal
          operationType={bulkOperationType}
          selectedItemsCount={selectedItems.size}
          selectedItemIds={Array.from(selectedItems)}
          selectedItems={items.filter(item => selectedItems.has(item.id))}
          onConfirm={handleBulkConfirm}
          onCancel={handleBulkCancel}
        />
      )}
    </div>
  );
};

export default Items;
