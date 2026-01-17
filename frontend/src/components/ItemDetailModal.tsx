import React, { useState, useEffect } from 'react';
import toast from 'react-hot-toast';
import { locationsApi, categoriesApi, itemsApi } from '../services/api';
import { Item, Location, Category } from '../types';
import StockOperationsModal from './StockOperationsModal';
import TransactionHistory from './TransactionHistory';
import { ImageManager } from './ImageManager';
import { CategorySelect } from './common/CategorySelect';
import { formatDateTime } from '../utils/date';

interface ItemDetailModalProps {
  item: Item;
  onClose: () => void;
  onUpdate: () => void;
}

const ItemDetailModal: React.FC<ItemDetailModalProps> = ({ item, onClose, onUpdate }) => {
  const [isEditing, setIsEditing] = useState(false);
  const [editedItem, setEditedItem] = useState<Partial<Item>>({});
  const [locations, setLocations] = useState<Location[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [saving, setSaving] = useState(false);
  const [recategorizing, setRecategorizing] = useState(false);
  const [recategorizePreview, setRecategorizePreview] = useState<any>(null);
  const [manualCategoryOverride, setManualCategoryOverride] = useState<number | ''>('');
  const [showStockModal, setShowStockModal] = useState(false);
  const [itemProjects, setItemProjects] = useState<any>(null);
  const [loadingProjects, setLoadingProjects] = useState(false);

  useEffect(() => {
    Promise.all([
      locationsApi.getAll(),
      categoriesApi.getAll()
    ]).then(([locs, cats]) => {
      setLocations(locs);
      setCategories(cats);
    });
    setIsEditing(false);
    setEditedItem({});

    // Fetch projects using this item
    setLoadingProjects(true);
    itemsApi.getItemProjects(item.id)
      .then(data => setItemProjects(data))
      .catch(() => setItemProjects(null))
      .finally(() => setLoadingProjects(false));
  }, [item]);

  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };

    document.addEventListener('keydown', handleEscape);
    return () => document.removeEventListener('keydown', handleEscape);
  }, [onClose]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await itemsApi.update(item.id, editedItem);
      onUpdate();
      onClose();
      setIsEditing(false);
    } catch (error: any) {
      toast.error('Failed to save: ' + (error.response?.data?.detail || error.message));
    } finally {
      setSaving(false);
    }
  };

  const handleLoadRecategorizePreview = async () => {
    setRecategorizing(true);
    setManualCategoryOverride('');
    try {
      const preview = await itemsApi.recategorizePreview(item.id);
      setRecategorizePreview(preview);
    } catch (error: any) {
      toast.error('Failed to load preview: ' + (error.response?.data?.detail || error.message));
    } finally {
      setRecategorizing(false);
    }
  };

  const handleApplyRecategorize = async () => {
    setRecategorizing(true);
    try {
      let result: any;

      if (manualCategoryOverride) {
        // Use manual category selection
        await itemsApi.update(item.id, { category_id: manualCategoryOverride });
        const selectedCategory = categories.find(c => c.id === Number(manualCategoryOverride));
        result = {
          category_id: manualCategoryOverride,
          category: selectedCategory?.name || '',
          subcategory: '',
          new_category_created: false
        };
      } else {
        // Use AI suggestion
        result = await itemsApi.recategorize(item.id);

        // Reload categories if new one was created
        if (result.new_category_created) {
          const cats = await categoriesApi.getAll();
          setCategories(cats);
        }
      }

      // Update the edited item state
      setEditedItem({
        ...editedItem,
        category_id: result.category_id,
        ai_category: result.category,
        ai_subcategory: result.subcategory
      });

      setRecategorizePreview(null);
      setManualCategoryOverride('');
      toast.success(`Applied: ${result.category}${result.subcategory ? ' > ' + result.subcategory : ''}`);
    } catch (error: any) {
      toast.error('Failed to recategorize: ' + (error.response?.data?.detail || error.message));
    } finally {
      setRecategorizing(false);
    }
  };

  const handleCancel = () => {
    setIsEditing(false);
    setEditedItem({});
  };

  const handleDelete = async () => {
    const confirmed = window.confirm(
      `Are you sure you want to delete "${item.title}"?\n\nItem will be moved to Trash and can be restored later.`
    );

    if (!confirmed) return;

    setSaving(true);
    try {
      await itemsApi.delete(item.id);
      onUpdate();
      onClose();
    } catch (error: any) {
      toast.error('Failed to delete: ' + (error.response?.data?.detail || error.message));
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <div className="fixed inset-0 bg-black bg-opacity-50 dark:bg-opacity-70 flex items-center justify-center p-2 sm:p-4 z-50" onClick={onClose}>
        <div className="bg-white dark:bg-gray-800 rounded-lg max-w-3xl w-full max-h-[95vh] sm:max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
          <div className="p-4 sm:p-6">
            {/* Header - Stack on mobile */}
            <div className="flex flex-col sm:flex-row sm:justify-between sm:items-start gap-3 mb-4">
              <div className="flex-1 min-w-0">
                {isEditing ? (
                  <input
                    type="text"
                    value={editedItem.title ?? item.title}
                    onChange={(e) => setEditedItem({...editedItem, title: e.target.value})}
                    className="text-xl sm:text-2xl font-bold text-gray-900 dark:text-white border-b-2 border-indigo-500 dark:border-indigo-400 w-full focus:outline-none bg-transparent"
                  />
                ) : (
                  <h2 className="text-xl sm:text-2xl font-bold text-gray-900 dark:text-white pr-10 sm:pr-0">{item.title}</h2>
                )}
              </div>

              {/* Action buttons - Larger on mobile */}
              <div className="flex gap-2 sm:ml-4 absolute top-4 right-4 sm:relative sm:top-auto sm:right-auto">
                {!isEditing ? (
                  <button
                    onClick={() => setIsEditing(true)}
                    className="px-4 py-2 sm:px-3 sm:py-1 text-sm bg-indigo-600 dark:bg-indigo-700 text-white rounded hover:bg-indigo-700 dark:hover:bg-indigo-600 min-h-[44px] sm:min-h-0"
                  >
                    Edit
                  </button>
                ) : (
                  <>
                    <button
                      onClick={handleSave}
                      disabled={saving}
                      className="px-4 py-2 sm:px-3 sm:py-1 text-sm bg-green-600 dark:bg-green-700 text-white rounded hover:bg-green-700 dark:hover:bg-green-600 disabled:bg-gray-400 dark:disabled:bg-gray-600 min-h-[44px] sm:min-h-0"
                    >
                      {saving ? 'Saving...' : 'Save'}
                    </button>
                    <button
                      onClick={handleCancel}
                      disabled={saving}
                      className="px-4 py-2 sm:px-3 sm:py-1 text-sm bg-gray-500 dark:bg-gray-600 text-white rounded hover:bg-gray-600 dark:hover:bg-gray-500 disabled:bg-gray-400 dark:disabled:bg-gray-700 min-h-[44px] sm:min-h-0"
                    >
                      Cancel
                    </button>
                  </>
                )}
                <button
                  onClick={onClose}
                  className="text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-gray-400 p-2 min-h-[44px] min-w-[44px] sm:min-h-0 sm:min-w-0 flex items-center justify-center"
                >
                  <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
            </div>

            {/* Image Manager */}
            <div className="mb-6">
              <ImageManager
                itemId={item.id}
                onImagesChange={async () => {
                  const updatedItem = await itemsApi.getById(item.id);
                  onUpdate();
                }}
              />
            </div>

            {/* Basic Info - Single column on mobile */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-6">
              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">SKU</p>
                <p className="text-base text-gray-900 dark:text-white">{item.sku}</p>
              </div>

              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Quantity Total</p>
                {isEditing ? (
                  <input
                    type="number"
                    min="0"
                    value={editedItem.quantity_total ?? item.quantity_total}
                    onChange={(e) => setEditedItem({...editedItem, quantity_total: parseInt(e.target.value) || 0})}
                    className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  />
                ) : (
                  <p className="text-base text-gray-900 dark:text-white">{item.quantity_total}</p>
                )}
              </div>

              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Quantity Available</p>
                {isEditing ? (
                  <input
                    type="number"
                    min="0"
                    value={editedItem.quantity_available ?? item.quantity_available}
                    onChange={(e) => setEditedItem({...editedItem, quantity_available: parseInt(e.target.value) || 0})}
                    className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  />
                ) : (
                  <p className="text-base text-gray-900 dark:text-white">{item.quantity_available}</p>
                )}
              </div>

              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Cost Per Unit ({item.currency})</p>
                {isEditing ? (
                  <input
                    type="number"
                    min="0"
                    step="0.0001"
                    value={editedItem.cost_per_unit ?? item.cost_per_unit}
                    onChange={(e) => setEditedItem({...editedItem, cost_per_unit: parseFloat(e.target.value) || 0})}
                    className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    title="Cost per individual unit"
                  />
                ) : (
                  <p className="text-base text-gray-900 dark:text-white">${item.cost_per_unit.toFixed(4)}</p>
                )}
              </div>

              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Package Cost</p>
                <p className="text-base text-gray-900 dark:text-white">
                  ${item.specifications?.units_per_package
                    ? (item.cost_per_unit * item.specifications.units_per_package).toFixed(2)
                    : item.cost_per_unit.toFixed(2)}
                </p>
                {item.specifications?.units_per_package && item.specifications.units_per_package > 1 && (
                  <p className="text-xs text-gray-500 dark:text-gray-400">
                    (${item.cost_per_unit.toFixed(4)} × {item.specifications.units_per_package} units)
                  </p>
                )}
              </div>

              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Total Inventory Value</p>
                <p className="text-base font-semibold text-gray-900 dark:text-white">
                  ${(item.cost_per_unit * item.quantity_total).toFixed(2)}
                </p>
                <p className="text-xs text-gray-500 dark:text-gray-400">
                  (${item.cost_per_unit.toFixed(4)} × {item.quantity_total} units)
                </p>
              </div>

              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Purchase Date</p>
                <p className="text-base text-gray-900 dark:text-white">
                  {item.date_added
                    ? formatDateTime(item.date_added)
                    : 'Not recorded'}
                </p>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Category</p>
                  {isEditing && !recategorizePreview && (
                    <button
                      onClick={handleLoadRecategorizePreview}
                      disabled={recategorizing}
                      className="text-xs text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300 disabled:opacity-50"
                    >
                      {recategorizing ? 'Loading...' : 'Re-categorize with AI'}
                    </button>
                  )}
                </div>
                {isEditing ? (
                  <>
                    <CategorySelect
                      value={editedItem.category_id ?? item.category_id ?? ''}
                      onChange={(val) => setEditedItem({...editedItem, category_id: val ? Number(val) : undefined})}
                      categories={categories}
                      valueType="id"
                      className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    />

                    {recategorizePreview && (
                      <div className="mt-2 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded p-3 space-y-2">
                        <div className="text-sm font-semibold text-blue-900 dark:text-blue-100">
                          AI Suggestion
                        </div>
                        <div className="text-sm text-gray-700 dark:text-gray-300">
                          <span className="text-gray-600 dark:text-gray-400">
                            {item.ai_category || 'Uncategorized'}
                            {item.ai_subcategory && ` > ${item.ai_subcategory}`}
                          </span>
                          <span className="mx-2 text-blue-500">→</span>
                          <span className={manualCategoryOverride ? 'text-orange-600 dark:text-orange-400 font-medium' : 'text-blue-700 dark:text-blue-300 font-medium'}>
                            {manualCategoryOverride ? 'Manual override' : `${recategorizePreview.category}${recategorizePreview.subcategory ? ` > ${recategorizePreview.subcategory}` : ''}`}
                          </span>
                        </div>
                        {recategorizePreview.confidence && !manualCategoryOverride && (
                          <div className="text-xs text-gray-500 dark:text-gray-400">
                            Confidence: {recategorizePreview.confidence}
                          </div>
                        )}

                        <div>
                          <label className="text-xs text-gray-600 dark:text-gray-400 block mb-1">
                            Or select different category:
                          </label>
                          <CategorySelect
                            value={manualCategoryOverride}
                            onChange={(val) => setManualCategoryOverride(val as number)}
                            categories={categories}
                            valueType="id"
                            className="text-xs px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                            placeholder="Use AI suggestion"
                          />
                        </div>

                        <div className="flex gap-2 mt-2">
                          <button
                            onClick={handleApplyRecategorize}
                            disabled={recategorizing}
                            className="px-4 py-2 sm:px-3 sm:py-1 text-xs sm:text-xs bg-blue-600 text-white rounded hover:bg-blue-700 disabled:opacity-50 min-h-[44px] sm:min-h-0"
                          >
                            {recategorizing ? 'Applying...' : 'Apply'}
                          </button>
                          <button
                            onClick={() => {
                              setRecategorizePreview(null);
                              setManualCategoryOverride('');
                            }}
                            disabled={recategorizing}
                            className="px-4 py-2 sm:px-3 sm:py-1 text-xs sm:text-xs border border-gray-300 dark:border-gray-600 rounded text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700 disabled:opacity-50 min-h-[44px] sm:min-h-0"
                          >
                            Cancel
                          </button>
                        </div>
                      </div>
                    )}
                  </>
                ) : (
                  <p className="text-base text-gray-900 dark:text-white">{item.category_name || item.ai_category}</p>
                )}
              </div>

              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Location</p>
                {isEditing ? (
                  <select
                    value={editedItem.location_id ?? item.location_id ?? ''}
                    onChange={(e) => setEditedItem({...editedItem, location_id: e.target.value ? parseInt(e.target.value) : undefined})}
                    className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  >
                    <option value="">No location</option>
                    {locations.map(loc => (
                      <option key={loc.id} value={loc.id}>{loc.name}</option>
                    ))}
                  </select>
                ) : (
                  <p className="text-base text-gray-900 dark:text-white">{item.location_name || 'Not assigned'}</p>
                )}
              </div>

              <div>
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Condition</p>
                {isEditing ? (
                  <select
                    value={editedItem.condition ?? item.condition}
                    onChange={(e) => setEditedItem({...editedItem, condition: e.target.value})}
                    className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  >
                    <option value="new">New</option>
                    <option value="used">Used</option>
                    <option value="refurbished">Refurbished</option>
                    <option value="damaged">Damaged</option>
                  </select>
                ) : (
                  <p className="text-base text-gray-900 dark:text-white capitalize">{item.condition}</p>
                )}
              </div>
            </div>

            {/* AI-Generated Description / Notes */}
            <div className="mb-6">
              <p className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Description / Usage Notes</p>
              {isEditing ? (
                <textarea
                  value={editedItem.usage_notes ?? item.usage_notes ?? ''}
                  onChange={(e) => setEditedItem({...editedItem, usage_notes: e.target.value})}
                  className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  rows={3}
                />
              ) : (
                <p className="text-base text-gray-700 dark:text-gray-300">{item.usage_notes || 'No description'}</p>
              )}
            </div>

            {/* Comments */}
            {(isEditing || item.comments) && (
              <div className="mb-6">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Comments</p>
                {isEditing ? (
                  <textarea
                    value={editedItem.comments ?? item.comments ?? ''}
                    onChange={(e) => setEditedItem({...editedItem, comments: e.target.value})}
                    className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    rows={2}
                  />
                ) : (
                  <p className="text-base text-gray-700 dark:text-gray-300">{item.comments}</p>
                )}
              </div>
            )}

            {/* Location Notes */}
            {(isEditing || item.location_notes) && (
              <div className="mb-6">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Location Notes</p>
                {isEditing ? (
                  <textarea
                    value={editedItem.location_notes ?? item.location_notes ?? ''}
                    onChange={(e) => setEditedItem({...editedItem, location_notes: e.target.value})}
                    className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    rows={2}
                  />
                ) : (
                  <p className="text-base text-gray-700 dark:text-gray-300">{item.location_notes}</p>
                )}
              </div>
            )}

            {/* Storage Container */}
            {(isEditing || item.storage_container) && (
              <div className="mb-6">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Storage Container / Box</p>
                {isEditing ? (
                  <input
                    type="text"
                    value={editedItem.storage_container ?? item.storage_container ?? ''}
                    onChange={(e) => setEditedItem({...editedItem, storage_container: e.target.value})}
                    placeholder="e.g., Box A1, Drawer 3, Red Toolbox"
                    className="w-full px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-400 dark:placeholder-gray-500"
                  />
                ) : (
                  <p className="text-base text-gray-700 dark:text-gray-300">{item.storage_container}</p>
                )}
              </div>
            )}

            {/* Tags */}
            {item.tags && (
              <div className="mb-6">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Tags</p>
                <div className="flex flex-wrap gap-2">
                  {item.tags.split(',').map((tag, idx) => (
                    <span key={idx} className="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-indigo-100 dark:bg-indigo-900 text-indigo-800 dark:text-indigo-200">
                      {tag.trim()}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Key Specifications */}
            {item.specifications?.key_specs && (
              <div className="mb-6">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Key Specifications</p>
                <div className="bg-gray-50 dark:bg-gray-700 rounded p-4">
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {Object.entries(item.specifications.key_specs).map(([key, value]) => (
                      <div key={key}>
                        <dt className="text-xs font-medium text-gray-500 dark:text-gray-400">{key.replace(/_/g, ' ')}</dt>
                        <dd className="text-sm text-gray-900 dark:text-white">{String(value)}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              </div>
            )}

            {/* Package Info */}
            {item.specifications?.units_per_package && (
              <div className="mb-6">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Package Information</p>
                <div className="bg-blue-50 dark:bg-blue-900/30 rounded p-4">
                  <p className="text-sm text-gray-700 dark:text-gray-300">
                    <span className="font-medium">{item.specifications.units_per_package}</span> units per package ×
                    <span className="font-medium"> {item.specifications.packages_ordered}</span> packages ordered =
                    <span className="font-medium"> {item.quantity_total}</span> total units
                  </p>
                </div>
              </div>
            )}

            {/* Order Information */}
            {item.specifications?.order_number && (
              <div className="mb-6 p-4 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-700 rounded">
                <p className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">📋 Order Information</p>
                <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
                  <div>
                    <dt className="text-gray-600 dark:text-gray-400">Order Number:</dt>
                    <dd className="text-gray-900 dark:text-white font-medium">{item.specifications.order_number}</dd>
                  </div>
                  {item.specifications.supplier && (
                    <div>
                      <dt className="text-gray-600 dark:text-gray-400">Supplier:</dt>
                      <dd className="text-gray-900 dark:text-white">{item.specifications.supplier}</dd>
                    </div>
                  )}
                  {item.specifications.order_date && (
                    <div>
                      <dt className="text-gray-600 dark:text-gray-400">Order Date:</dt>
                      <dd className="text-gray-900 dark:text-white">{item.specifications.order_date}</dd>
                    </div>
                  )}
                  {item.specifications.order_total && (
                    <div>
                      <dt className="text-gray-600 dark:text-gray-400">Order Total:</dt>
                      <dd className="text-gray-900 dark:text-white">${item.specifications.order_total}</dd>
                    </div>
                  )}
                </dl>
              </div>
            )}

            {/* Order History */}
            {item.order_items && item.order_items.length > 0 && (
              <div className="mb-6">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">
                  Order History ({item.order_items.length})
                </p>
                <div className="space-y-2">
                  {item.order_items.map((orderItem: any) => (
                    <div key={orderItem.id} className="bg-gray-50 dark:bg-gray-700 rounded p-3 border border-gray-200 dark:border-gray-600">
                      <div className="flex justify-between mb-1">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-medium text-gray-700 dark:text-gray-300">
                            Order #{orderItem.order?.order_number || orderItem.order_id}
                            {orderItem.order?.order_date && ` - ${new Date(orderItem.order.order_date).toLocaleDateString()}`}
                          </span>
                          {orderItem.order?.source_file_path && (
                            <a
                              href={`${import.meta.env.VITE_API_URL || ''}/api/orders/${orderItem.order.id}/pdf`}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 px-2 py-0.5 text-xs bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300 rounded hover:bg-red-200 dark:hover:bg-red-900/50"
                              title="View source PDF"
                            >
                              <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20">
                                <path d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4zm2 6a1 1 0 011-1h6a1 1 0 110 2H7a1 1 0 01-1-1zm1 3a1 1 0 100 2h6a1 1 0 100-2H7z" />
                              </svg>
                              PDF
                            </a>
                          )}
                        </div>
                        {orderItem.order?.supplier && (
                          <span className="text-xs text-gray-500 dark:text-gray-400">{orderItem.order.supplier}</span>
                        )}
                      </div>
                      <div className="text-sm text-gray-700 dark:text-gray-300">
                        <span className="font-medium">{orderItem.quantity_ordered}</span> ordered,
                        <span className="font-medium"> {orderItem.quantity_received}</span> received @ ${orderItem.price_per_unit.toFixed(2)}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Product Link */}
            {item.product_url && (
              <div className="mb-6">
                <a
                  href={item.product_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300 text-sm font-medium"
                >
                  View Original Product →
                </a>
              </div>
            )}

            {/* Attributes (raw) */}
            {item.specifications?.attributes && (
              <div className="mb-6">
                <p className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Original Attributes</p>
                <p className="text-xs text-gray-500 dark:text-gray-400 bg-gray-50 dark:bg-gray-700 rounded p-3">{item.specifications.attributes}</p>
              </div>
            )}

            {/* Stock Operations Section */}
            {!isEditing && (
              <div className="mt-6 border-t border-gray-200 dark:border-gray-700 pt-6">
                <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-4">Stock Management</h3>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
                  <div className="text-center p-3 bg-gray-50 dark:bg-gray-700 rounded">
                    <div className="text-2xl font-bold text-gray-900 dark:text-white">{item.quantity_available}</div>
                    <div className="text-xs text-gray-600 dark:text-gray-400">Available</div>
                  </div>
                  <div className="text-center p-3 bg-gray-50 dark:bg-gray-700 rounded">
                    <div className="text-2xl font-bold text-gray-900 dark:text-white">{item.quantity_reserved}</div>
                    <div className="text-xs text-gray-600 dark:text-gray-400">Reserved</div>
                  </div>
                  <div className="text-center p-3 bg-gray-50 dark:bg-gray-700 rounded">
                    <div className="text-2xl font-bold text-gray-900 dark:text-white">{item.quantity_used}</div>
                    <div className="text-xs text-gray-600 dark:text-gray-400">Used</div>
                  </div>
                  <div className="text-center p-3 bg-gray-50 dark:bg-gray-700 rounded">
                    <div className="text-2xl font-bold text-gray-900 dark:text-white">{item.quantity_total}</div>
                    <div className="text-xs text-gray-600 dark:text-gray-400">Total</div>
                  </div>
                </div>

                <button
                  onClick={() => setShowStockModal(true)}
                  className="w-full px-4 py-3 sm:py-2 bg-indigo-600 dark:bg-indigo-700 hover:bg-indigo-700 dark:hover:bg-indigo-600 text-white rounded font-medium min-h-[44px] sm:min-h-0"
                >
                  Stock Operations
                </button>
              </div>
            )}

            {/* Used in Projects Section */}
            {!isEditing && (
              <div className="mt-6 border-t border-gray-200 dark:border-gray-700 pt-6">
                <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-4">Used in Projects</h3>

                {loadingProjects ? (
                  <div className="text-center py-4 text-gray-500 dark:text-gray-400">
                    Loading projects...
                  </div>
                ) : itemProjects && itemProjects.projects && itemProjects.projects.length > 0 ? (
                  <div className="space-y-3">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-4">
                      <div className="text-center p-3 bg-blue-50 dark:bg-blue-900/30 rounded">
                        <div className="text-2xl font-bold text-blue-900 dark:text-blue-100">{itemProjects.total_allocated}</div>
                        <div className="text-xs text-blue-600 dark:text-blue-400">Total Allocated</div>
                      </div>
                      <div className="text-center p-3 bg-green-50 dark:bg-green-900/30 rounded">
                        <div className="text-2xl font-bold text-green-900 dark:text-green-100">{itemProjects.total_used}</div>
                        <div className="text-xs text-green-600 dark:text-green-400">Total Used</div>
                      </div>
                    </div>

                    {itemProjects.projects.map((proj: any) => (
                      <div key={proj.project_id} className="bg-gray-50 dark:bg-gray-700 rounded p-4 border border-gray-200 dark:border-gray-600">
                        <div className="flex justify-between items-start mb-2">
                          <a
                            href={`/projects/${proj.project_id}`}
                            className="font-medium text-blue-600 dark:text-blue-400 hover:underline"
                          >
                            {proj.project_name}
                          </a>
                          <span className={`px-2 py-1 text-xs rounded capitalize ${
                            proj.project_status === 'planning' ? 'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300' :
                            proj.project_status === 'in_progress' ? 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-300' :
                            'bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-300'
                          }`}>
                            {proj.project_status.replace('_', ' ')}
                          </span>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-sm">
                          <div>
                            <span className="text-gray-500 dark:text-gray-400">Needed:</span>
                            <span className="ml-1 font-medium text-gray-900 dark:text-white">{proj.quantity_needed}</span>
                          </div>
                          <div>
                            <span className="text-gray-500 dark:text-gray-400">Allocated:</span>
                            <span className="ml-1 font-medium text-gray-900 dark:text-white">{proj.quantity_allocated}</span>
                          </div>
                          <div>
                            <span className="text-gray-500 dark:text-gray-400">Used:</span>
                            <span className="ml-1 font-medium text-green-600 dark:text-green-400">{proj.quantity_used}</span>
                          </div>
                        </div>
                        {proj.notes && (
                          <div className="mt-2 text-xs text-gray-600 dark:text-gray-400">{proj.notes}</div>
                        )}
                        {proj.is_optional && (
                          <span className="inline-block mt-2 text-xs text-gray-500 dark:text-gray-400">(Optional)</span>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-center py-4 text-gray-500 dark:text-gray-400">
                    Not used in any active projects
                  </div>
                )}
              </div>
            )}

            {/* Transaction History Section */}
            {!isEditing && (
              <div className="mt-6 border-t border-gray-200 dark:border-gray-700 pt-6">
                <TransactionHistory itemId={item.id} />
              </div>
            )}

            {/* Delete Section */}
            {!isEditing && (
              <div className="pt-4 border-t border-gray-200 dark:border-gray-700">
                <button
                  onClick={handleDelete}
                  disabled={saving}
                  className="w-full px-4 py-3 sm:py-2 text-sm bg-red-600 dark:bg-red-700 text-white rounded hover:bg-red-700 dark:hover:bg-red-600 disabled:bg-gray-400 dark:disabled:bg-gray-600 min-h-[44px] sm:min-h-0"
                >
                  {saving ? 'Deleting...' : 'Delete Item'}
                </button>
                <p className="text-xs text-gray-500 dark:text-gray-400 mt-2 text-center">
                  Note: Item will be moved to Trash. You can restore it later from Admin → Trash.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Stock Operations Modal */}
      {showStockModal && (
        <StockOperationsModal
          item={item}
          onClose={() => setShowStockModal(false)}
          onSuccess={() => {
            onUpdate();
            onClose();
          }}
        />
      )}
    </>
  );
};

export default ItemDetailModal;
