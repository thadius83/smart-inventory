import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import api from '../services/api';
import toast from 'react-hot-toast';
import { ProjectWithBOM, BOMItem, Item } from '../types';

const statusColors: Record<string, string> = {
  planning: 'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300',
  in_progress: 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-300',
  completed: 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300',
  on_hold: 'bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-300',
  cancelled: 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300',
};

const ProjectDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [project, setProject] = useState<ProjectWithBOM | null>(null);
  const [loading, setLoading] = useState(true);
  const [showAddBOMModal, setShowAddBOMModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [itemSearch, setItemSearch] = useState('');
  const [searchResults, setSearchResults] = useState<Item[]>([]);
  const [newBOMItem, setNewBOMItem] = useState({
    item_id: null as number | null,
    item_title: '',
    quantity_needed: '',
    estimated_cost_per_unit: '',
    notes: '',
    is_optional: false,
    category: '',
  });
  const [editProject, setEditProject] = useState({
    name: '',
    description: '',
    status: 'planning',
    estimated_cost: '',
    actual_cost: '',
    notes: '',
    tags_text: '',
  });
  const [shoppingList, setShoppingList] = useState<any>(null);
  const [loadingShoppingList, setLoadingShoppingList] = useState(false);

  useEffect(() => {
    loadProject();
    loadShoppingList();
  }, [id]);

  const loadProject = async () => {
    try {
      setLoading(true);
      const response = await api.get<ProjectWithBOM>(`/api/projects/${id}`);
      setProject(response.data);
      setEditProject({
        name: response.data.name,
        description: response.data.description || '',
        status: response.data.status,
        estimated_cost: response.data.estimated_cost?.toString() || '',
        actual_cost: response.data.actual_cost?.toString() || '',
        notes: response.data.notes || '',
        tags_text: response.data.tags_text || '',
      });
    } catch (error: any) {
      console.error('Failed to load project:', error);
      toast.error('Failed to load project');
      navigate('/projects');
    } finally {
      setLoading(false);
    }
  };

  const searchItems = async (query: string) => {
    if (query.length < 2) {
      setSearchResults([]);
      return;
    }
    try {
      const response = await api.get<{ items: Item[] }>(`/api/items?search=${encodeURIComponent(query)}&limit=10`);
      setSearchResults(response.data.items);
    } catch (error) {
      console.error('Failed to search items:', error);
    }
  };

  const handleAddBOMItem = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!newBOMItem.item_id) {
      toast.error('Please select an inventory item');
      return;
    }

    try {
      const payload: any = {
        item_id: newBOMItem.item_id,
        quantity_needed: parseInt(newBOMItem.quantity_needed),
        is_optional: newBOMItem.is_optional,
      };

      if (newBOMItem.estimated_cost_per_unit) {
        payload.estimated_cost_per_unit = parseFloat(newBOMItem.estimated_cost_per_unit);
      }
      if (newBOMItem.notes) payload.notes = newBOMItem.notes;

      await api.post(`/api/projects/${id}/bom`, payload);
      toast.success('BOM item added successfully');
      setShowAddBOMModal(false);
      setNewBOMItem({
        item_id: null,
        item_title: '',
        quantity_needed: '',
        estimated_cost_per_unit: '',
        notes: '',
        is_optional: false,
        category: '',
      });
      setItemSearch('');
      setSearchResults([]);
      loadProject();
      loadShoppingList();
    } catch (error: any) {
      console.error('Failed to add BOM item:', error);
      toast.error(error.response?.data?.detail || 'Failed to add BOM item');
    }
  };

  const handleUpdateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload: any = {
        name: editProject.name,
        description: editProject.description || undefined,
        status: editProject.status,
        notes: editProject.notes || undefined,
        tags_text: editProject.tags_text || undefined,
      };
      if (editProject.estimated_cost) {
        payload.estimated_cost = parseFloat(editProject.estimated_cost);
      }
      if (editProject.actual_cost) {
        payload.actual_cost = parseFloat(editProject.actual_cost);
      }

      await api.patch(`/api/projects/${id}`, payload);
      toast.success('Project updated successfully');
      setShowEditModal(false);
      loadProject();
      loadShoppingList();
    } catch (error: any) {
      console.error('Failed to update project:', error);
      toast.error(error.response?.data?.detail || 'Failed to update project');
    }
  };

  const handleAllocateStock = async (bomItemId: number, quantity: number, availableQty: number) => {
    if (quantity > availableQty) {
      const shortage = quantity - availableQty;
      if (!confirm(`Only ${availableQty} units in stock. ${shortage} will be backordered. Continue?`)) {
        return;
      }
    }

    try {
      const response = await api.post(`/api/projects/bom/${bomItemId}/allocate`, {
        bom_item_id: bomItemId,
        quantity,
      });

      const data = response.data;
      if (data.shortage && data.shortage > 0) {
        toast.success(`${data.message}`, { duration: 5000 });
      } else {
        toast.success(data.message);
      }
      loadProject();
      loadShoppingList();
    } catch (error: any) {
      const errorMsg = error.response?.data?.detail || error.message || 'Failed to allocate stock';
      toast.error(errorMsg);
    }
  };

  const handleDeallocateStock = async (bomItemId: number, quantity: number) => {
    try {
      const response = await api.post(`/api/projects/bom/${bomItemId}/deallocate`, {
        bom_item_id: bomItemId,
        quantity,
      });
      const data = response.data;
      // Prefer backend message/actual_deallocated to avoid confusing users when clamped
      if (data?.message) {
        toast.success(data.message);
      } else if (data?.actual_deallocated !== undefined) {
        toast.success(`Deallocated ${data.actual_deallocated} units`);
      } else {
        toast.success(`Deallocated ${quantity} units`);
      }
      loadProject();
      loadShoppingList();
    } catch (error: any) {
      console.error('Failed to deallocate stock:', error);
      toast.error(error.response?.data?.detail || 'Failed to deallocate stock');
    }
  };

  const handleDeleteBOMItem = async (bomItemId: number) => {
    if (!confirm('Are you sure you want to remove this item from the BOM?')) return;
    try {
      await api.delete(`/api/projects/bom/${bomItemId}`);
      toast.success('BOM item removed');
      loadProject();
      loadShoppingList();
    } catch (error: any) {
      console.error('Failed to delete BOM item:', error);
      toast.error(error.response?.data?.detail || 'Failed to delete BOM item');
    }
  };

  const handleDeleteProject = async () => {
    if (!confirm('Are you sure you want to delete this project? This will remove all BOM items.')) return;
    try {
      await api.delete(`/api/projects/${id}`);
      toast.success('Project deleted');
      navigate('/projects');
    } catch (error: any) {
      console.error('Failed to delete project:', error);
      toast.error(error.response?.data?.detail || 'Failed to delete project');
    }
  };

  const selectInventoryItem = (item: Item) => {
    setNewBOMItem({
      ...newBOMItem,
      item_id: item.id,
      item_title: item.title,
      estimated_cost_per_unit: item.cost_per_unit?.toString() || '',
    });
    setItemSearch(item.title);
    setSearchResults([]);
  };

  const loadShoppingList = async () => {
    if (!id) return;
    try {
      setLoadingShoppingList(true);
      const response = await api.get(`/api/projects/${id}/shopping-list`);
      setShoppingList(response.data);
    } catch (error: any) {
      if (error.response?.status !== 404) {
        console.error('Failed to load shopping list:', error);
      }
    } finally {
      setLoadingShoppingList(false);
    }
  };

  const exportShoppingList = async (format: 'txt' | 'csv') => {
    try {
      const response = await api.get(
        `/api/projects/${id}/shopping-list/export?format=${format}`,
        { responseType: 'blob' }
      );

      // Create download link
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `shopping_list_${project?.name.replace(/\s+/g, '_')}.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);

      toast.success(`Shopping list exported as ${format.toUpperCase()}`);
    } catch (error: any) {
      console.error('Failed to export shopping list:', error);
      toast.error('Failed to export shopping list');
    }
  };

  const formatCurrency = (amount?: number | string) => {
    if (amount === null || amount === undefined) return '$0.00';
    const num = typeof amount === 'string' ? parseFloat(amount) : amount;
    if (isNaN(num)) return '$0.00';
    return `$${num.toFixed(2)}`;
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-screen">
        <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
        <span className="ml-3 text-gray-600 dark:text-gray-400">Loading project...</span>
      </div>
    );
  }

  if (!project) return null;

  return (
    <div className="p-6">
      {/* Header */}
      <div className="mb-6">
        <div className="flex justify-between items-start mb-4">
          <div className="flex-1">
            <div className="flex items-center gap-3 mb-2">
              <button
                onClick={() => navigate('/projects')}
                className="text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white"
              >
                ← Back
              </button>
              <h1 className="text-3xl font-bold text-gray-900 dark:text-white">{project.name}</h1>
              <span className={`px-3 py-1 text-sm font-medium rounded capitalize ${statusColors[project.status]}`}>
                {project.status.replace('_', ' ')}
              </span>
            </div>
            {project.description && (
              <p className="text-gray-600 dark:text-gray-400">{project.description}</p>
            )}
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => setShowEditModal(true)}
              className="px-4 py-2 bg-gray-100 dark:bg-gray-700 hover:bg-gray-200 dark:hover:bg-gray-600 text-gray-700 dark:text-gray-300 rounded-lg font-medium"
            >
              Edit
            </button>
            <button
              onClick={handleDeleteProject}
              className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-lg font-medium"
            >
              Delete
            </button>
          </div>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-4 gap-4 mb-4">
          <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4">
            <div className="text-sm text-gray-500 dark:text-gray-400">BOM Items</div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">{project.bom_item_count || 0}</div>
          </div>
          <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4">
            <div className="text-sm text-gray-500 dark:text-gray-400">Allocated / Needed</div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {project.total_allocated || 0} / {project.total_needed || 0}
            </div>
          </div>
          <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4">
            <div className="text-sm text-gray-500 dark:text-gray-400">Estimated Cost</div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {formatCurrency(project.estimated_cost)}
            </div>
          </div>
          <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4">
            <div className="text-sm text-gray-500 dark:text-gray-400">Actual Cost</div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {formatCurrency(project.actual_cost)}
            </div>
          </div>
        </div>

        {project.tags_text && (
          <div className="flex flex-wrap gap-2 mb-4">
            {project.tags_text.split(',').map((tag, idx) => (
              <span
                key={idx}
                className="px-3 py-1 text-sm bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded"
              >
                {tag.trim()}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* BOM Section */}
      <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700">
        <div className="p-4 border-b border-gray-200 dark:border-gray-700 flex justify-between items-center">
          <h2 className="text-xl font-bold text-gray-900 dark:text-white">Bill of Materials</h2>
          <button
            onClick={() => setShowAddBOMModal(true)}
            className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium"
          >
            + Add Item
          </button>
        </div>

        {project.bom_items.length === 0 ? (
          <div className="p-8 text-center text-gray-600 dark:text-gray-400">
            No BOM items yet. Add items from inventory or create a wishlist.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 dark:bg-gray-700">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Item</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Location</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Category</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Needed</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Allocated</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Available</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
                {project.bom_items.map((item) => (
                  <tr key={item.id} className="hover:bg-gray-50 dark:hover:bg-gray-700">
                    <td className="px-4 py-3">
                      {item.item_id ? (
                        <Link
                          to={`/items?id=${item.item_id}`}
                          className="font-medium text-blue-600 dark:text-blue-400 hover:underline"
                        >
                          {item.item_title}
                        </Link>
                      ) : (
                        <div className="font-medium text-gray-900 dark:text-white">
                          {item.item_title || 'Wishlist Item'}
                        </div>
                      )}
                      {item.is_optional && (
                        <span className="ml-2 text-xs text-gray-500 dark:text-gray-400">(Optional)</span>
                      )}
                      {item.notes && (
                        <div className="text-sm text-gray-500 dark:text-gray-400">{item.notes}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-600 dark:text-gray-400">
                      {item.item_id ? (item.item_location || '-') : '-'}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-600 dark:text-gray-400">
                      {item.item_category || item.category || '-'}
                    </td>
                    <td className="px-4 py-3 text-sm font-medium text-gray-900 dark:text-white">
                      <input
                        type="number"
                        min="1"
                        value={item.quantity_needed}
                        onChange={async (e) => {
                          const newQty = parseInt(e.target.value);
                          if (newQty > 0) {
                            try {
                              await api.patch(`/api/projects/bom/${item.id}`, {
                                quantity_needed: newQty
                              });
                              loadProject();
                            } catch (error: any) {
                              toast.error('Failed to update quantity');
                            }
                          }
                        }}
                        className="w-20 px-2 py-1 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <div className="text-sm font-medium text-gray-900 dark:text-white">
                        {item.quantity_allocated}
                      </div>
                      {item.quantity_allocated < item.quantity_needed && (
                        <div className="text-xs text-yellow-600 dark:text-yellow-400">
                          Need {item.quantity_needed - item.quantity_allocated} more
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-600 dark:text-gray-400">
                      {item.item_id ? (
                        <>
                          <span className={item.item_quantity_available === 0 ? 'text-red-600 dark:text-red-400 font-medium' : ''}>
                            {item.item_quantity_available || 0}
                          </span>
                          {item.quantity_allocated > 0 &&
                            item.item_quantity_reserved !== undefined &&
                            item.item_quantity_reserved < item.quantity_allocated && (
                            <div className="text-xs text-red-600 dark:text-red-400">
                              ⚠ Backordered
                            </div>
                          )}
                        </>
                      ) : '-'}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex gap-2">
                        {item.item_id && (
                          <>
                            <button
                              onClick={() => {
                                const qty = prompt(`How many units to allocate? (Available: ${item.item_quantity_available || 0})`);
                                if (qty) handleAllocateStock(item.id, parseInt(qty), item.item_quantity_available || 0);
                              }}
                              className="text-xs px-2 py-1 bg-blue-600 hover:bg-blue-700 text-white rounded"
                            >
                              Allocate
                            </button>
                            {item.quantity_allocated > 0 && (
                              <button
                                onClick={() => {
                                  const qty = prompt(`Deallocate how many? (max ${item.quantity_allocated})`);
                                  if (qty) handleDeallocateStock(item.id, parseInt(qty));
                                }}
                                className="text-xs px-2 py-1 bg-yellow-600 hover:bg-yellow-700 text-white rounded"
                              >
                                Release
                              </button>
                            )}
                          </>
                        )}
                        <button
                          onClick={() => handleDeleteBOMItem(item.id)}
                          className="text-xs px-2 py-1 bg-red-600 hover:bg-red-700 text-white rounded"
                        >
                          Remove
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Shopping List Section */}
      {shoppingList && shoppingList.items && shoppingList.items.length > 0 && (
        <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 mt-6">
          <div className="p-4 border-b border-gray-200 dark:border-gray-700 flex justify-between items-center">
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Shopping List</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                Items needed but not yet allocated ({shoppingList.items.length} items)
              </p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => exportShoppingList('txt')}
                className="px-4 py-2 bg-gray-600 hover:bg-gray-700 text-white rounded-lg font-medium"
              >
                Export TXT
              </button>
              <button
                onClick={() => exportShoppingList('csv')}
                className="px-4 py-2 bg-green-600 hover:bg-green-700 text-white rounded-lg font-medium"
              >
                Export CSV
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 dark:bg-gray-700">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Item</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Location</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Category</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Needed</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Allocated</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Shortage</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase">Est. Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
                {shoppingList.items.map((item: any) => (
                  <tr key={item.bom_item_id} className="hover:bg-gray-50 dark:hover:bg-gray-700">
                    <td className="px-4 py-3">
                      <div className="font-medium text-gray-900 dark:text-white">
                        {item.title}
                      </div>
                      {item.sku && (
                        <div className="text-sm text-gray-500 dark:text-gray-400">
                          SKU: {item.sku}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-sm text-gray-600 dark:text-gray-400">
                        {item.location || '-'}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-sm text-gray-600 dark:text-gray-400">
                        {item.category || '-'}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-sm text-gray-900 dark:text-white">
                        {item.quantity_needed}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-sm text-gray-600 dark:text-gray-400">
                        {item.quantity_allocated}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="px-2 py-1 bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300 rounded text-sm font-medium">
                        {item.shortage}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-sm text-gray-900 dark:text-white">
                        {formatCurrency(item.estimated_cost)}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {shoppingList.total_cost > 0 && (
            <div className="p-4 bg-gray-50 dark:bg-gray-700 border-t border-gray-200 dark:border-gray-600">
              <div className="flex justify-end">
                <div className="text-right">
                  <div className="text-sm text-gray-600 dark:text-gray-400">
                    Estimated Shopping List Cost
                  </div>
                  <div className="text-xl font-bold text-gray-900 dark:text-white">
                    {formatCurrency(shoppingList.total_cost)}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Add BOM Item Modal */}
      {showAddBOMModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white dark:bg-gray-800 rounded-lg max-w-2xl w-full p-6 max-h-[90vh] overflow-y-auto">
            <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-4">Add BOM Item</h2>
            <form onSubmit={handleAddBOMItem}>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                    Search Inventory Item *
                  </label>
                  <input
                    type="text"
                    required
                    value={itemSearch}
                    onChange={(e) => {
                      setItemSearch(e.target.value);
                      searchItems(e.target.value);
                    }}
                    className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    placeholder="Search by SKU or title..."
                  />
                  {searchResults.length > 0 && (
                    <div className="mt-2 border border-gray-300 dark:border-gray-600 rounded-lg max-h-60 overflow-y-auto bg-white dark:bg-gray-700">
                      {searchResults.map((item) => (
                        <div
                          key={item.id}
                          onClick={() => selectInventoryItem(item)}
                          className="px-3 py-2 hover:bg-gray-100 dark:hover:bg-gray-600 cursor-pointer border-b border-gray-200 dark:border-gray-600 last:border-b-0"
                        >
                          <div className="font-medium text-gray-900 dark:text-white">{item.title}</div>
                          <div className="text-xs text-gray-500 dark:text-gray-400">
                            SKU: {item.sku} | Available: {item.quantity_available} | Location: {item.location_name || '-'}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                  {newBOMItem.item_id && (
                    <div className="mt-2 p-3 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-700 rounded-lg">
                      <div className="text-sm font-medium text-green-900 dark:text-green-300">
                        Selected: {newBOMItem.item_title}
                      </div>
                    </div>
                  )}
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                      Quantity Needed *
                    </label>
                    <input
                      type="number"
                      required
                      min="1"
                      value={newBOMItem.quantity_needed}
                      onChange={(e) => setNewBOMItem({ ...newBOMItem, quantity_needed: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                      Estimated Cost Per Unit
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={newBOMItem.estimated_cost_per_unit}
                      onChange={(e) => setNewBOMItem({ ...newBOMItem, estimated_cost_per_unit: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                    Notes
                  </label>
                  <textarea
                    value={newBOMItem.notes}
                    onChange={(e) => setNewBOMItem({ ...newBOMItem, notes: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    rows={2}
                  />
                </div>

                <div className="flex items-center">
                  <input
                    type="checkbox"
                    id="is_optional"
                    checked={newBOMItem.is_optional}
                    onChange={(e) => setNewBOMItem({ ...newBOMItem, is_optional: e.target.checked })}
                    className="mr-2"
                  />
                  <label htmlFor="is_optional" className="text-sm text-gray-700 dark:text-gray-300">
                    Optional component
                  </label>
                </div>
              </div>

              <div className="mt-6 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => {
                    setShowAddBOMModal(false);
                    setNewBOMItem({
                      item_id: null,
                      item_title: '',
                      quantity_needed: '',
                      estimated_cost_per_unit: '',
                      notes: '',
                      is_optional: false,
                      category: '',
                    });
                    setItemSearch('');
                    setSearchResults([]);
                  }}
                  className="px-4 py-2 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium"
                >
                  Add to BOM
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Project Modal */}
      {showEditModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white dark:bg-gray-800 rounded-lg max-w-2xl w-full p-6">
            <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-4">Edit Project</h2>
            <form onSubmit={handleUpdateProject}>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                    Project Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={editProject.name}
                    onChange={(e) => setEditProject({ ...editProject, name: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                    Description
                  </label>
                  <textarea
                    value={editProject.description}
                    onChange={(e) => setEditProject({ ...editProject, description: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    rows={3}
                  />
                </div>

                <div className="grid grid-cols-3 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                      Status
                    </label>
                    <select
                      value={editProject.status}
                      onChange={(e) => setEditProject({ ...editProject, status: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    >
                      <option value="planning">Planning</option>
                      <option value="in_progress">In Progress</option>
                      <option value="on_hold">On Hold</option>
                      <option value="completed">Completed</option>
                      <option value="cancelled">Cancelled</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                      Estimated Cost
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={editProject.estimated_cost}
                      onChange={(e) => setEditProject({ ...editProject, estimated_cost: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                      Actual Cost
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={editProject.actual_cost}
                      onChange={(e) => setEditProject({ ...editProject, actual_cost: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                    Tags (comma-separated)
                  </label>
                  <input
                    type="text"
                    value={editProject.tags_text}
                    onChange={(e) => setEditProject({ ...editProject, tags_text: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                    Notes
                  </label>
                  <textarea
                    value={editProject.notes}
                    onChange={(e) => setEditProject({ ...editProject, notes: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                    rows={2}
                  />
                </div>
              </div>

              <div className="mt-6 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setShowEditModal(false)}
                  className="px-4 py-2 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default ProjectDetail;
