import { useState, useEffect } from 'react';
import { itemsApi } from '../services/api';
import { Item } from '../types';
import { formatDateTime } from '../utils/date';

export default function DeletedItems() {
  const [items, setItems] = useState<Item[]>([]);
  const [loading, setLoading] = useState(true);
  const [restoring, setRestoring] = useState<number | null>(null);
  const [deleting, setDeleting] = useState<number | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const [bulkWorking, setBulkWorking] = useState(false);

  const loadDeletedItems = async () => {
    try {
      setLoading(true);
      const data = await itemsApi.getDeleted();
      setItems(data);
    } catch (error: any) {
      console.error('Failed to load deleted items:', error);
      alert('Failed to load deleted items: ' + (error.response?.data?.detail || error.message));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDeletedItems();
  }, []);

  const handleRestore = async (item: Item) => {
    const confirmed = window.confirm(
      `Restore "${item.title}"?\n\nThis will move the item back to your active inventory.`
    );

    if (!confirmed) return;

    setRestoring(item.id);
    try {
      await itemsApi.restore(item.id);
      await loadDeletedItems(); // Refresh list
      alert(`✅ "${item.title}" has been restored to your inventory.`);
    } catch (error: any) {
      alert('Failed to restore: ' + (error.response?.data?.detail || error.message));
    } finally {
      setRestoring(null);
    }
  };

  const handlePermanentDelete = async (item: Item) => {
    const confirmed = window.confirm(
      `⚠️ PERMANENTLY DELETE "${item.title}"?\n\n` +
      `This action CANNOT be undone!\n` +
      `The item will be completely removed from the database.\n\n` +
      `Are you absolutely sure?`
    );

    if (!confirmed) return;

    // Double confirmation for permanent deletion
    const doubleConfirmed = window.confirm(
      `Final confirmation: Delete "${item.title}" permanently?`
    );

    if (!doubleConfirmed) return;

    setDeleting(item.id);
    try {
      await itemsApi.permanentDelete(item.id);
      await loadDeletedItems(); // Refresh list
      alert(`🗑️ "${item.title}" has been permanently deleted.`);
    } catch (error: any) {
      alert('Failed to delete: ' + (error.response?.data?.detail || error.message));
    } finally {
      setDeleting(null);
    }
  };

  const toggleSelect = (id: number, checked: boolean) => {
    const next = new Set(selectedIds);
    if (checked) {
      next.add(id);
    } else {
      next.delete(id);
    }
    setSelectedIds(next);
  };

  const handleSelectAll = (checked: boolean) => {
    if (checked) {
      setSelectedIds(new Set(items.map(i => i.id)));
    } else {
      setSelectedIds(new Set());
    }
  };

  const handleBulkRestore = async () => {
    if (selectedIds.size === 0) return;
    setBulkWorking(true);
    try {
      for (const id of Array.from(selectedIds)) {
        await itemsApi.restore(id);
      }
      await loadDeletedItems();
      setSelectedIds(new Set());
      alert(`✅ Restored ${selectedIds.size} item(s).`);
    } catch (error: any) {
      alert('Bulk restore failed: ' + (error.response?.data?.detail || error.message));
    } finally {
      setBulkWorking(false);
    }
  };

  const handleBulkDelete = async () => {
    if (selectedIds.size === 0) return;
    if (!confirm(`⚠️ Permanently delete ${selectedIds.size} item(s)? This cannot be undone.`)) return;
    setBulkWorking(true);
    try {
      for (const id of Array.from(selectedIds)) {
        await itemsApi.permanentDelete(id);
      }
      await loadDeletedItems();
      setSelectedIds(new Set());
      alert(`🗑️ Deleted ${selectedIds.size} item(s).`);
    } catch (error: any) {
      alert('Bulk delete failed: ' + (error.response?.data?.detail || error.message));
    } finally {
      setBulkWorking(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-lg text-gray-600 dark:text-gray-400">Loading deleted items...</div>
      </div>
    );
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-2">Deleted Items</h1>
        <p className="text-gray-600 dark:text-gray-400">
          Items you've deleted are kept here temporarily. You can restore them or they will be
          permanently removed after 30 days.
        </p>
      </div>

      {items.length === 0 ? (
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-12 text-center">
          <div className="text-6xl mb-4">🗑️</div>
          <h2 className="text-2xl font-semibold text-gray-900 dark:text-white mb-2">No deleted items</h2>
          <p className="text-gray-600 dark:text-gray-400">Items you delete will appear here for recovery.</p>
        </div>
      ) : (
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow overflow-hidden">
          <div className="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900">
            <div className="flex items-center space-x-3">
              <input
                type="checkbox"
                checked={selectedIds.size === items.length}
                ref={(el) => {
                  if (el) el.indeterminate = selectedIds.size > 0 && selectedIds.size < items.length;
                }}
                onChange={(e) => handleSelectAll(e.target.checked)}
                className="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded"
              />
              <span className="text-sm text-gray-700 dark:text-gray-300">
                Select all ({selectedIds.size}/{items.length})
              </span>
            </div>
            <div className="space-x-2">
              <button
                onClick={handleBulkRestore}
                disabled={selectedIds.size === 0 || bulkWorking}
                className="px-3 py-1.5 bg-green-600 text-white rounded hover:bg-green-700 disabled:bg-gray-400 text-sm"
              >
                Restore Selected
              </button>
              <button
                onClick={handleBulkDelete}
                disabled={selectedIds.size === 0 || bulkWorking}
                className="px-3 py-1.5 bg-red-600 text-white rounded hover:bg-red-700 disabled:bg-gray-400 text-sm"
              >
                Delete Selected
              </button>
            </div>
          </div>
          <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
            <thead className="bg-gray-50 dark:bg-gray-900">
              <tr>
                <th className="px-4 py-3">
                  <span className="sr-only">Select</span>
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                  Item
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                  Category
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                  Quantity
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                  Deleted
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
          <tbody className="bg-white dark:bg-gray-800 divide-y divide-gray-200 dark:divide-gray-700">
            {items.map((item) => (
              <tr key={item.id} className="hover:bg-gray-50 dark:hover:bg-gray-700">
                <td className="px-4 py-4 whitespace-nowrap">
                  <input
                    type="checkbox"
                    checked={selectedIds.has(item.id)}
                    onChange={(e) => toggleSelect(item.id, e.target.checked)}
                    className="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded"
                  />
                </td>
                <td className="px-6 py-4">
                  <div className="flex items-center">
                    {item.images && item.images.length > 0 && (
                      <img
                        src={item.images[0].url || item.images[0].thumbnail_url}
                          alt={item.title}
                          className="w-12 h-12 object-cover rounded mr-4"
                        />
                      )}
                      <div>
                        <div className="text-sm font-medium text-gray-900 dark:text-white">{item.title}</div>
                        {item.sku && (
                          <div className="text-sm text-gray-500 dark:text-gray-400">SKU: {item.sku}</div>
                        )}
                      </div>
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div className="text-sm text-gray-900 dark:text-white">
                      {item.category_name || item.ai_category || 'Uncategorized'}
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div className="text-sm text-gray-900 dark:text-white">{item.quantity_total || 0}</div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div className="text-sm text-gray-500 dark:text-gray-400">
                      {item.deleted_at
                        ? formatDateTime(item.deleted_at)
                        : 'Unknown'}
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                    <div className="flex items-center justify-end gap-2">
                      <button
                        onClick={() => handleRestore(item)}
                        disabled={restoring === item.id || deleting === item.id}
                        className="inline-flex items-center px-3 py-1.5 bg-green-600 dark:bg-green-700 text-white rounded hover:bg-green-700 dark:hover:bg-green-600 disabled:bg-gray-400 dark:disabled:bg-gray-600 disabled:cursor-not-allowed"
                      >
                        {restoring === item.id ? 'Restoring...' : 'Restore'}
                      </button>
                      <button
                        onClick={() => handlePermanentDelete(item)}
                        disabled={restoring === item.id || deleting === item.id}
                        className="inline-flex items-center px-3 py-1.5 bg-red-600 dark:bg-red-700 text-white rounded hover:bg-red-700 dark:hover:bg-red-600 disabled:bg-gray-400 dark:disabled:bg-gray-600 disabled:cursor-not-allowed"
                      >
                        {deleting === item.id ? 'Deleting...' : 'Delete Forever'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {items.length > 0 && (
        <div className="mt-4 text-sm text-gray-600 dark:text-gray-400">
          <p>
            <strong>{items.length}</strong> deleted item{items.length !== 1 ? 's' : ''}
          </p>
        </div>
      )}
    </div>
  );
}
