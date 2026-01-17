import { useState, useEffect } from 'react';
import { inventoriesApi } from '../services/api';
import { Inventory, InventoryStats } from '../types';

export default function InventoriesAdmin() {
  const [inventories, setInventories] = useState<InventoryStats[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    icon: '📦',
    color: '#3B82F6'
  });

  useEffect(() => {
    loadInventories();
  }, []);

  const loadInventories = async () => {
    try {
      setLoading(true);
      const data = await inventoriesApi.getStats();
      setInventories(data);
    } catch (error) {
      console.error('Failed to load inventories:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await inventoriesApi.create(formData);
      setShowForm(false);
      setFormData({ name: '', description: '', icon: '📦', color: '#3B82F6' });
      loadInventories();
    } catch (error: any) {
      alert(`Failed to create inventory: ${error.response?.data?.detail || error.message}`);
    }
  };

  const handleDelete = async (id: number, name: string) => {
    if (!confirm(`Delete inventory "${name}"?`)) return;
    try {
      await inventoriesApi.delete(id);
      loadInventories();
    } catch (error: any) {
      alert(`Failed to delete: ${error.response?.data?.detail || error.message}`);
    }
  };

  if (loading) {
    return <div className="p-6 text-gray-600 dark:text-gray-400">Loading...</div>;
  }

  return (
    <div className="px-4 py-6 max-w-5xl mx-auto">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-white">Manage Inventories</h1>
          <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">Create and organize separate inventories</p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="px-4 py-2 bg-blue-600 dark:bg-blue-700 text-white rounded hover:bg-blue-700 dark:hover:bg-blue-600"
        >
          {showForm ? 'Cancel' : 'New Inventory'}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="bg-white dark:bg-gray-800 rounded-lg shadow p-6 mb-6">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Name</label>
              <input
                type="text"
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Icon</label>
              <input
                type="text"
                value={formData.icon}
                onChange={(e) => setFormData({ ...formData, icon: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
              />
            </div>
          </div>
          <div className="mt-4">
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Description</label>
            <textarea
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
              rows={2}
            />
          </div>
          <div className="mt-4 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="px-4 py-2 bg-gray-200 dark:bg-gray-600 text-gray-800 dark:text-gray-100 rounded hover:bg-gray-300 dark:hover:bg-gray-500"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 bg-blue-600 dark:bg-blue-700 text-white rounded hover:bg-blue-700 dark:hover:bg-blue-600"
            >
              Create
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {inventories.map(inv => (
          <div key={inv.id} className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
            <div className="flex items-start justify-between mb-4">
              <div className="flex items-center">
                <div className="text-3xl mr-3">{inv.icon}</div>
                <div>
                  <h3 className="text-lg font-bold text-gray-900 dark:text-white">{inv.name}</h3>
                  {inv.description && (
                    <p className="text-sm text-gray-600 dark:text-gray-400">{inv.description}</p>
                  )}
                </div>
              </div>
              {!inv.is_default && (
                <button
                  onClick={() => handleDelete(inv.id, inv.name)}
                  className="text-red-600 dark:text-red-400 hover:text-red-800 dark:hover:text-red-300 text-sm"
                >
                  Delete
                </button>
              )}
            </div>
            <div className="grid grid-cols-3 gap-4 text-center">
              <div>
                <div className="text-2xl font-bold text-gray-900 dark:text-white">{inv.item_count}</div>
                <div className="text-xs text-gray-600 dark:text-gray-400">Items</div>
              </div>
              <div>
                <div className="text-2xl font-bold text-gray-900 dark:text-white">{inv.category_count}</div>
                <div className="text-xs text-gray-600 dark:text-gray-400">Categories</div>
              </div>
              <div>
                <div className="text-2xl font-bold text-gray-900 dark:text-white">
                  ${inv.total_value.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                </div>
                <div className="text-xs text-gray-600 dark:text-gray-400">Value</div>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
