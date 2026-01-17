import React, { useState, useEffect } from 'react';
import { locationsApi, categoriesApi, inventoriesApi, bulkOperationsApi } from '../services/api';
import { Location, Category, Item, Inventory } from '../types';
import { CategorySelect } from './common/CategorySelect';
import { InventorySelect } from './common/InventorySelect';

interface BulkOperationModalProps {
  operationType: 'move-location' | 'add-tags' | 'remove-tags' | 'update-category' | 'recategorize' | 'change-inventory' | 'delete';
  selectedItemsCount: number;
  selectedItemIds: number[];
  selectedItems: Item[];
  onConfirm: (params: any) => void;
  onCancel: () => void;
}

const BulkOperationModal: React.FC<BulkOperationModalProps> = ({
  operationType,
  selectedItemsCount,
  selectedItemIds,
  selectedItems,
  onConfirm,
  onCancel
}) => {
  // Move Location state
  const [locationId, setLocationId] = useState<number | ''>('');
  const [storageContainer, setStorageContainer] = useState('');
  const [locations, setLocations] = useState<Location[]>([]);

  // Tags state (for add-tags)
  const [tagInput, setTagInput] = useState('');
  const [tags, setTags] = useState<string[]>([]);

  // Existing tags state (for remove-tags)
  const [existingTags, setExistingTags] = useState<Array<{ name: string; count: number }>>([]);
  const [tagsToRemove, setTagsToRemove] = useState<string[]>([]);

  // Category state
  const [categoryId, setCategoryId] = useState<number | ''>('');
  const [categories, setCategories] = useState<Category[]>([]);

  // Inventory state
  const [inventoryId, setInventoryId] = useState<number | ''>('');
  const [inventories, setInventories] = useState<Inventory[]>([]);

  // Recategorize state
  const [filterType, setFilterType] = useState<'selected' | 'category' | 'inventory'>('selected');
  const [filterCategoryId, setFilterCategoryId] = useState<number | ''>('');
  const [filterInventoryId, setFilterInventoryId] = useState<number | ''>('');
  const [recategorizing, setRecategorizing] = useState(false);
  const [recategorizePreview, setRecategorizePreview] = useState<any>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [selectedSuggestions, setSelectedSuggestions] = useState<Set<number>>(new Set());
  const [manualOverrides, setManualOverrides] = useState<Map<number, number>>(new Map()); // item_id -> category_id
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Load preview when filter changes
  useEffect(() => {
    if (operationType !== 'recategorize') return;

    const loadPreview = async () => {
      setLoadingPreview(true);
      setRecategorizePreview(null);
      setSelectedSuggestions(new Set());

      try {
        let params: any = {};

        if (filterType === 'selected' && selectedItemIds.length > 0) {
          params.item_ids = selectedItemIds;
        } else if (filterType === 'category' && filterCategoryId) {
          params.category_id = filterCategoryId;
        } else if (filterType === 'inventory' && filterInventoryId) {
          params.inventory_id = filterInventoryId;
        } else {
          // No valid filter yet
          setLoadingPreview(false);
          return;
        }

        const preview = await bulkOperationsApi.recategorizePreview(params);
        setRecategorizePreview(preview);

        // Select all suggestions by default
        if (preview && preview.suggestions) {
          const allItemIds = preview.suggestions.map((s: any) => s.item_id);
          setSelectedSuggestions(new Set(allItemIds));
        }

        // Reset manual overrides
        setManualOverrides(new Map());
      } catch (error) {
        console.error('Failed to load preview:', error);
      } finally {
        setLoadingPreview(false);
      }
    };

    loadPreview();
  }, [operationType, filterType, filterCategoryId, filterInventoryId, selectedItemIds]);

  // Load data based on operation type
  useEffect(() => {
    // Reset submitting state when modal opens
    setIsSubmitting(false);

    const loadData = async () => {
      try {
        if (operationType === 'move-location') {
          const locs = await locationsApi.getAll();
          setLocations(locs);
        } else if (operationType === 'update-category') {
          const cats = await categoriesApi.getAll();
          setCategories(cats);
        } else if (operationType === 'recategorize') {
          const [cats, invs] = await Promise.all([
            categoriesApi.getAll(),
            inventoriesApi.getAll()
          ]);
          setCategories(cats);
          setInventories(invs);
        } else if (operationType === 'change-inventory') {
          const invs = await inventoriesApi.getAll();
          setInventories(invs);
        } else if (operationType === 'remove-tags') {
          // Extract existing tags from selected items
          const tagCounts = new Map<string, number>();

          selectedItems.forEach((item) => {
            if (!item.tags) return;

            // Handle both string (comma-separated) and array formats
            let tagsArray: string[] = [];

            if (typeof item.tags === 'string') {
              // Split comma-separated string
              tagsArray = item.tags.split(',').map((t: string) => t.trim()).filter((t: string) => t);
            } else if (Array.isArray(item.tags as any)) {
              // Already an array - extract names (legacy format)
              tagsArray = (item.tags as any[]).map((tag: any) =>
                typeof tag === 'string' ? tag : tag.name
              ).filter((t: string) => t);
            }

            // Count occurrences
            tagsArray.forEach(tagName => {
              tagCounts.set(tagName, (tagCounts.get(tagName) || 0) + 1);
            });
          });

          // Convert to array with counts
          const existingTagsArray = Array.from(tagCounts.entries())
            .map(([name, count]) => ({ name, count }))
            .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));

          setExistingTags(existingTagsArray);
        }
      } catch (error) {
        console.error('Failed to load data:', error);
      }
    };
    loadData();
  }, [operationType, selectedItems]);

  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onCancel();
      }
    };

    document.addEventListener('keydown', handleEscape);
    return () => document.removeEventListener('keydown', handleEscape);
  }, [onCancel]);

  const handleAddTag = () => {
    const trimmed = tagInput.trim();
    if (trimmed && !tags.includes(trimmed)) {
      setTags([...tags, trimmed]);
      setTagInput('');
    }
  };

  const handleRemoveTag = (tagToRemove: string) => {
    setTags(tags.filter(t => t !== tagToRemove));
  };

  const toggleTagForRemoval = (tagName: string) => {
    if (tagsToRemove.includes(tagName)) {
      setTagsToRemove(tagsToRemove.filter(t => t !== tagName));
    } else {
      setTagsToRemove([...tagsToRemove, tagName]);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleAddTag();
    }
  };

  const toggleSuggestion = (itemId: number) => {
    const newSelected = new Set(selectedSuggestions);
    if (newSelected.has(itemId)) {
      newSelected.delete(itemId);
    } else {
      newSelected.add(itemId);
    }
    setSelectedSuggestions(newSelected);
  };

  const toggleAllSuggestions = () => {
    if (!recategorizePreview) return;

    if (selectedSuggestions.size === recategorizePreview.suggestions.length) {
      // Deselect all
      setSelectedSuggestions(new Set());
    } else {
      // Select all
      const allItemIds = recategorizePreview.suggestions.map((s: any) => s.item_id);
      setSelectedSuggestions(new Set(allItemIds));
    }
  };

  const setManualCategory = (itemId: number, categoryId: number | '') => {
    const newOverrides = new Map(manualOverrides);
    if (categoryId === '') {
      newOverrides.delete(itemId);
    } else {
      newOverrides.set(itemId, Number(categoryId));
    }
    setManualOverrides(newOverrides);
  };

  const handleConfirm = async () => {
    if (isSubmitting) return;
    setIsSubmitting(true);

    let params: any = {};

    switch (operationType) {
      case 'move-location':
        if (!locationId) {
          alert('Please select a location');
          return;
        }

        // Check if items are already in this location + container
        const itemsAlreadyAtLocation = selectedItems.filter(
          item => item.location_id === Number(locationId) &&
                  (item.storage_container || '').toLowerCase().trim() === (storageContainer || '').toLowerCase().trim()
        );

        if (itemsAlreadyAtLocation.length === selectedItems.length) {
          alert('All selected items are already at this location/container');
          return;
        }

        if (itemsAlreadyAtLocation.length > 0) {
          const proceed = window.confirm(
            `Warning: ${itemsAlreadyAtLocation.length} of ${selectedItems.length} items are already at this location.\n\nContinue moving the remaining ${selectedItems.length - itemsAlreadyAtLocation.length} items?`
          );
          if (!proceed) return;
        }

        params = {
          location_id: locationId,
          storage_container: storageContainer || undefined
        };
        break;

      case 'add-tags':
        if (tags.length === 0) {
          alert('Please add at least one tag');
          return;
        }

        // Check if any items already have these tags
        const duplicateTags = tags.filter(newTag => {
          return selectedItems.some(item => {
            if (!item.tags) return false;

            let itemTags: string[] = [];
            if (typeof item.tags === 'string') {
              itemTags = item.tags.split(',').map((t: string) => t.trim()).filter((t: string) => t);
            } else if (Array.isArray(item.tags as any)) {
              itemTags = (item.tags as any[]).map((tag: any) =>
                typeof tag === 'string' ? tag : tag.name
              ).filter((t: string) => t);
            }

            return itemTags.includes(newTag);
          });
        });

        if (duplicateTags.length > 0) {
          const proceed = window.confirm(
            `Warning: Some items already have these tags: ${duplicateTags.join(', ')}\n\nThis will create duplicate tags. Continue anyway?`
          );
          if (!proceed) return;
        }

        params = { tag_names: tags };
        break;

      case 'remove-tags':
        if (tagsToRemove.length === 0) {
          alert('Please select at least one tag to remove');
          return;
        }
        params = { tag_names: tagsToRemove };
        break;

      case 'update-category':
        if (!categoryId) {
          alert('Please select a category');
          return;
        }
        params = { category_id: categoryId };
        break;

      case 'recategorize':
        if (selectedSuggestions.size === 0) {
          alert('Please select at least one suggestion to apply');
          return;
        }
        // Separate items into AI suggestions vs manual overrides
        const selectedArray = Array.from(selectedSuggestions);
        const itemsForAI = selectedArray.filter(id => !manualOverrides.has(id));
        const itemsForManual = selectedArray.filter(id => manualOverrides.has(id));

        // Helper to convert string confidence to float
        const normalizeConfidence = (conf: any): number => {
          if (typeof conf === 'number') return conf;
          if (typeof conf === 'string') {
            const lower = conf.toLowerCase();
            if (lower === 'high') return 0.9;
            if (lower === 'medium') return 0.7;
            if (lower === 'low') return 0.5;
            const parsed = parseFloat(conf);
            return isNaN(parsed) ? 0.5 : parsed;
          }
          return 0.5; // Default if undefined/null
        };

        // Build suggestions array from preview to avoid re-running AI
        const suggestions = [];
        if (recategorizePreview?.suggestions) {
          for (const sugg of recategorizePreview.suggestions) {
            if (selectedArray.includes(sugg.item_id)) {
              // Check if user manually overrode this item
              if (manualOverrides.has(sugg.item_id)) {
                // Find the category name from the override category ID
                const overrideCat = categories.find(c => c.id === manualOverrides.get(sugg.item_id));
                if (overrideCat) {
                  // Use manual override instead of AI suggestion
                  // If category has parent_id, it's a subcategory - find parent
                  if (overrideCat.parent_id) {
                    const parentCat = categories.find(c => c.id === overrideCat.parent_id);
                    suggestions.push({
                      item_id: sugg.item_id,
                      suggested_category: parentCat?.name || '',
                      suggested_subcategory: overrideCat.name,
                      confidence: 1.0 // User-selected = 100% confidence
                    });
                  } else {
                    // It's a parent category
                    suggestions.push({
                      item_id: sugg.item_id,
                      suggested_category: overrideCat.name,
                      suggested_subcategory: '',
                      confidence: 1.0 // User-selected = 100% confidence
                    });
                  }
                }
              } else {
                // Use AI suggestion
                suggestions.push({
                  item_id: sugg.item_id,
                  suggested_category: sugg.suggested_category,
                  suggested_subcategory: sugg.suggested_subcategory,
                  confidence: normalizeConfidence(sugg.confidence)
                });
              }
            }
          }
        }

        params = {
          item_ids: selectedArray,
          suggestions: suggestions
        };
        // Validate suggestions before sending
        const invalidSuggestions = suggestions.filter(s =>
          !s.item_id || !s.suggested_category || s.suggested_subcategory === undefined
        );
        if (invalidSuggestions.length > 0) {
          console.error('[RECATEGORIZE] Invalid suggestions found:', invalidSuggestions);
          alert(`Error: ${invalidSuggestions.length} suggestions have missing data`);
          setIsSubmitting(false);
          return;
        }

        console.log('[RECATEGORIZE] Sending params:', {
          item_ids_count: selectedArray.length,
          suggestions_count: suggestions.length,
          item_ids: selectedArray,
          suggestions: suggestions,
          preview_data: recategorizePreview
        });
        break;

      case 'change-inventory':
        if (!inventoryId) {
          alert('Please select an inventory');
          return;
        }

        // Debug logging
        console.log('Selected items:', selectedItems.map(i => ({ id: i.id, inventory_id: i.inventory_id })));
        console.log('Target inventory ID:', inventoryId, 'Type:', typeof inventoryId);

        // Check if all items are already in the selected inventory
        const itemsAlreadyInInventory = selectedItems.filter(
          item => {
            const match = item.inventory_id === Number(inventoryId);
            console.log(`Item ${item.id}: inventory_id=${item.inventory_id}, target=${Number(inventoryId)}, match=${match}`);
            return match;
          }
        );

        console.log('Items already in inventory:', itemsAlreadyInInventory.length, 'of', selectedItems.length);

        if (itemsAlreadyInInventory.length === selectedItems.length) {
          alert('All selected items are already in this inventory');
          return;
        }

        if (itemsAlreadyInInventory.length > 0) {
          const proceed = window.confirm(
            `Warning: ${itemsAlreadyInInventory.length} of ${selectedItems.length} items are already in this inventory.\n\nContinue moving the remaining ${selectedItems.length - itemsAlreadyInInventory.length} items?`
          );
          if (!proceed) return;
        }

        params = { inventory_id: inventoryId };
        break;

      case 'delete':
        const confirmed = window.confirm(
          `Are you sure you want to delete ${selectedItemsCount} items?\n\nItems will be moved to Trash and can be restored later.`
        );
        if (!confirmed) return;
        params = {};
        break;
    }

    try {
      await onConfirm(params);
    } catch (error) {
      console.error('Bulk operation failed:', error);
      setIsSubmitting(false);
    }
  };

  const getTitle = () => {
    switch (operationType) {
      case 'move-location':
        return `Move ${selectedItemsCount} items to location`;
      case 'add-tags':
        return `Add tags to ${selectedItemsCount} items`;
      case 'remove-tags':
        return `Remove tags from ${selectedItemsCount} items`;
      case 'update-category':
        return `Update category for ${selectedItemsCount} items`;
      case 'recategorize':
        return 'Re-categorize Items with AI';
      case 'change-inventory':
        return `Change inventory for ${selectedItemsCount} items`;
      case 'delete':
        return `Delete ${selectedItemsCount} items`;
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 dark:bg-opacity-70 flex items-center justify-center p-4 z-50" onClick={onCancel}>
      <div className="bg-white dark:bg-gray-800 rounded-lg max-w-md w-full p-6" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">{getTitle()}</h2>

        {/* Move Location Form */}
        {operationType === 'move-location' && (
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Destination Location *
              </label>
              <select
                value={locationId}
                onChange={(e) => setLocationId(Number(e.target.value))}
                className="block w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-indigo-500 focus:border-indigo-500"
              >
                <option value="">Select location...</option>
                {locations.map((loc) => (
                  <option key={loc.id} value={loc.id}>
                    {loc.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Storage Container (optional)
              </label>
              <input
                type="text"
                value={storageContainer}
                onChange={(e) => setStorageContainer(e.target.value)}
                placeholder="e.g., Drawer A3, Shelf 5"
                className="block w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-400 dark:placeholder-gray-500 focus:ring-indigo-500 focus:border-indigo-500"
              />
            </div>
          </div>
        )}

        {/* Add Tags Form */}
        {operationType === 'add-tags' && (
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Tags to Add *
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={tagInput}
                  onChange={(e) => setTagInput(e.target.value)}
                  onKeyPress={handleKeyPress}
                  placeholder="Type tag and press Enter"
                  className="flex-1 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-400 dark:placeholder-gray-500 focus:ring-indigo-500 focus:border-indigo-500"
                />
                <button
                  type="button"
                  onClick={handleAddTag}
                  className="px-4 py-2 bg-indigo-600 text-white rounded-md hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  Add
                </button>
              </div>
            </div>
            {tags.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {tags.map((tag) => (
                  <span
                    key={tag}
                    className="inline-flex items-center px-3 py-1 rounded-full text-sm bg-indigo-100 dark:bg-indigo-900 text-indigo-800 dark:text-indigo-200"
                  >
                    {tag}
                    <button
                      type="button"
                      onClick={() => handleRemoveTag(tag)}
                      className="ml-2 text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300"
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Remove Tags Form */}
        {operationType === 'remove-tags' && (
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Select tags to remove *
              </label>
              {existingTags.length === 0 ? (
                <p className="text-sm text-gray-500 dark:text-gray-400 italic">
                  No tags found on selected items
                </p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {existingTags.map(({ name, count }) => (
                    <button
                      key={name}
                      type="button"
                      onClick={() => toggleTagForRemoval(name)}
                      className={`inline-flex items-center px-3 py-1 rounded-full text-sm transition-colors ${
                        tagsToRemove.includes(name)
                          ? 'bg-red-600 text-white'
                          : 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-300 dark:hover:bg-gray-600'
                      }`}
                    >
                      {name}
                      <span className="ml-1.5 text-xs opacity-75">
                        ({count}/{selectedItemsCount})
                      </span>
                      {tagsToRemove.includes(name) && (
                        <span className="ml-1.5">×</span>
                      )}
                    </button>
                  ))}
                </div>
              )}
            </div>
            {tagsToRemove.length > 0 && (
              <p className="text-sm text-gray-600 dark:text-gray-400">
                {tagsToRemove.length} tag{tagsToRemove.length !== 1 ? 's' : ''} selected for removal
              </p>
            )}
          </div>
        )}

        {/* Update Category Form */}
        {operationType === 'update-category' && (
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                New Category *
              </label>
              <CategorySelect
                value={categoryId}
                onChange={(val) => setCategoryId(val as number)}
                categories={categories}
                valueType="id"
                required
                className="block w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-indigo-500 focus:border-indigo-500"
              />
            </div>
            <p className="text-sm text-gray-500 dark:text-gray-400">
              This will clear AI categorization for selected items.
            </p>
          </div>
        )}

        {/* Re-categorize Form */}
        {operationType === 'recategorize' && (
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Re-categorize Scope
              </label>
              <select
                value={filterType}
                onChange={(e) => setFilterType(e.target.value as 'selected' | 'category' | 'inventory')}
                className="block w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
              >
                <option value="selected">Selected Items ({selectedItemsCount})</option>
                <option value="category">All Items in Category</option>
                <option value="inventory">All Items in Inventory</option>
              </select>
            </div>

            {filterType === 'category' && (
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                  Category *
                </label>
                <CategorySelect
                  value={filterCategoryId}
                  onChange={(val) => setFilterCategoryId(val as number)}
                  categories={categories}
                  valueType="id"
                  required
                  className="block w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>
            )}

            {filterType === 'inventory' && (
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                  Inventory *
                </label>
                <InventorySelect
                  value={filterInventoryId as number}
                  onChange={(val) => setFilterInventoryId(val as number)}
                  inventories={inventories}
                  required
                  className="block w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>
            )}

            {/* Preview Card */}
            {loadingPreview && (
              <div className="bg-indigo-50 dark:bg-indigo-900/20 border border-indigo-200 dark:border-indigo-800 rounded-lg p-4">
                <div className="flex items-center gap-2 text-sm text-indigo-600 dark:text-indigo-400">
                  <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                  </svg>
                  Loading AI suggestions...
                </div>
              </div>
            )}

            {recategorizePreview && !loadingPreview && (
              <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-lg p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <h3 className="text-sm font-semibold text-blue-900 dark:text-blue-100">
                      AI Categorization Suggestions
                    </h3>
                    <label className="flex items-center gap-2 text-xs text-gray-600 dark:text-gray-400 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={selectedSuggestions.size === recategorizePreview.suggestions.length}
                        onChange={toggleAllSuggestions}
                        className="rounded"
                      />
                      Select All
                    </label>
                  </div>
                  <span className="text-xs text-blue-600 dark:text-blue-400">
                    {selectedSuggestions.size} of {recategorizePreview.total_items} selected
                  </span>
                </div>

                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {recategorizePreview.suggestions.map((suggestion: any) => {
                    const hasManualOverride = manualOverrides.has(suggestion.item_id);
                    const isSelected = selectedSuggestions.has(suggestion.item_id);

                    return (
                      <div
                        key={suggestion.item_id}
                        className={`bg-white dark:bg-gray-800 border rounded p-3 space-y-2 transition-colors ${
                          isSelected
                            ? 'border-blue-300 dark:border-blue-700'
                            : 'border-blue-100 dark:border-blue-900'
                        }`}
                      >
                        <div className="flex items-start gap-2">
                          <input
                            type="checkbox"
                            checked={isSelected}
                            onChange={() => toggleSuggestion(suggestion.item_id)}
                            className="mt-0.5 rounded"
                          />
                          <div className="flex-1 min-w-0">
                            <div className="text-sm font-medium text-gray-900 dark:text-white truncate">
                              {suggestion.item_title}
                            </div>
                            <div className="flex items-center gap-2 text-xs">
                              <span className="text-gray-600 dark:text-gray-400">
                                {suggestion.current_category || 'Uncategorized'}
                                {suggestion.current_subcategory && ` > ${suggestion.current_subcategory}`}
                              </span>
                              <span className="text-blue-500">→</span>
                              <span className={hasManualOverride ? 'text-orange-600 dark:text-orange-400 font-medium' : 'text-blue-700 dark:text-blue-300 font-medium'}>
                                {hasManualOverride ? 'Manual override' : `${suggestion.suggested_category}${suggestion.suggested_subcategory ? ` > ${suggestion.suggested_subcategory}` : ''}`}
                              </span>
                            </div>
                            {suggestion.confidence && !hasManualOverride && (
                              <div className="text-xs text-gray-500 dark:text-gray-400">
                                Confidence: {suggestion.confidence}
                              </div>
                            )}
                          </div>
                        </div>

                        {isSelected && (
                          <div className="ml-6">
                            <label className="text-xs text-gray-600 dark:text-gray-400 block mb-1">
                              Or select different category:
                            </label>
                            <CategorySelect
                              value={manualOverrides.get(suggestion.item_id) ?? ''}
                              onChange={(val) => setManualCategory(suggestion.item_id, typeof val === 'number' ? val : (val === '' ? '' : Number(val)))}
                              categories={categories}
                              valueType="id"
                              className="text-xs px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                              placeholder="Use AI suggestion"
                            />
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            <p className="text-sm text-gray-500 dark:text-gray-400">
              AI will re-analyze and suggest new categories for {
                filterType === 'selected'
                  ? `${selectedItemsCount} selected item${selectedItemsCount !== 1 ? 's' : ''}`
                  : filterType === 'category'
                  ? 'all items in the selected category'
                  : 'all items in the selected inventory'
              }.
            </p>

            {recategorizing && (
              <div className="flex items-center gap-2 text-sm text-indigo-600 dark:text-indigo-400">
                <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                </svg>
                Re-categorizing...
              </div>
            )}
          </div>
        )}

        {/* Change Inventory Form */}
        {operationType === 'change-inventory' && (
          <div className="space-y-4">
            <InventorySelect
              value={inventoryId as number}
              onChange={(val) => setInventoryId(val as number)}
              inventories={inventories}
              label="Destination Inventory"
              required
              className="block w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-indigo-500 focus:border-indigo-500"
            />
            <p className="text-sm text-gray-500 dark:text-gray-400">
              Items will be moved to the selected inventory.
            </p>
          </div>
        )}

        {/* Delete Confirmation */}
        {operationType === 'delete' && (
          <div className="space-y-4">
            <p className="text-sm text-gray-700 dark:text-gray-300">
              Are you sure you want to delete {selectedItemsCount} item{selectedItemsCount !== 1 ? 's' : ''}?
            </p>
            <p className="text-sm text-gray-500 dark:text-gray-400">
              Items will be moved to Trash and can be restored later.
            </p>
          </div>
        )}

        {/* Action Buttons */}
        <div className="mt-6 flex gap-3 justify-end">
          <button
            onClick={onCancel}
            disabled={isSubmitting}
            className="px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-md text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Cancel
          </button>
          <button
            onClick={handleConfirm}
            disabled={isSubmitting || (operationType === 'recategorize' && loadingPreview)}
            className="px-4 py-2 bg-indigo-600 text-white rounded-md hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isSubmitting ? (
              <span className="flex items-center gap-2">
                <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                </svg>
                Processing...
              </span>
            ) : operationType === 'recategorize' && loadingPreview ? (
              <span className="flex items-center gap-2">
                <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                </svg>
                Loading suggestions...
              </span>
            ) : (
              operationType === 'delete' ? 'Delete' : 'Confirm'
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

export default BulkOperationModal;
