import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { inventoriesApi, categoriesApi, itemsApi } from '../services/api';
import { InventoryStats } from '../types';
import api from '../services/api';

interface Backup {
  filename: string;
  size_mb: number;
  created_at: string;
}

export default function Admin() {
  const [inventories, setInventories] = useState<InventoryStats[]>([]);
  const [categoryCount, setCategoryCount] = useState(0);
  const [itemCount, setItemCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [backups, setBackups] = useState<Backup[]>([]);

  useEffect(() => {
    loadStats();
    loadBackups();
  }, []);

  const loadStats = async () => {
    try {
      setLoading(true);
      const [invStats, categories, items] = await Promise.all([
        inventoriesApi.getStats(),
        categoriesApi.getAll(),
        itemsApi.getAll({ page_size: 1 })
      ]);
      setInventories(invStats);
      setCategoryCount(categories.length);
      setItemCount(items.total);
    } catch (error) {
      console.error('Failed to load stats:', error);
    } finally {
      setLoading(false);
    }
  };

  const loadBackups = async () => {
    try {
      const response = await api.get<{ backups: Backup[], total: number, max_backups: number }>('/api/admin/backup/list');
      setBackups(response.data.backups);
    } catch (error) {
      console.error('Failed to load backups:', error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-600 dark:text-gray-400">Loading...</div>
      </div>
    );
  }

  const totalValue = inventories.reduce((sum, inv) => sum + inv.total_value, 0);

  return (
    <div className="px-4 py-6 max-w-7xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 dark:text-white">Admin Dashboard</h1>
        <p className="mt-2 text-gray-600 dark:text-gray-400">System management and configuration</p>
      </div>

      {/* Quick Stats */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <div className="text-sm font-medium text-gray-600 dark:text-gray-400">Total Items</div>
          <div className="text-3xl font-bold text-gray-900 dark:text-white mt-2">{itemCount}</div>
        </div>
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <div className="text-sm font-medium text-gray-600 dark:text-gray-400">Categories</div>
          <div className="text-3xl font-bold text-gray-900 dark:text-white mt-2">{categoryCount}</div>
        </div>
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <div className="text-sm font-medium text-gray-600 dark:text-gray-400">Inventories</div>
          <div className="text-3xl font-bold text-gray-900 dark:text-white mt-2">{inventories.length}</div>
        </div>
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <div className="text-sm font-medium text-gray-600 dark:text-gray-400">Total Value</div>
          <div className="text-3xl font-bold text-gray-900 dark:text-white mt-2">
            ${totalValue.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
        </div>
      </div>

      {/* Management Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Inventories */}
        <Link to="/admin/inventories" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">📦</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Manage Inventories</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Create and manage inventories</p>
            </div>
          </div>
          <div className="space-y-2">
            {inventories.map(inv => (
              <div key={inv.id} className="flex items-center justify-between text-sm">
                <span className="text-gray-700 dark:text-gray-300">
                  {inv.icon} {inv.name}
                </span>
                <span className="text-gray-600 dark:text-gray-400">{inv.item_count} items</span>
              </div>
            ))}
          </div>
        </Link>

        {/* Categories */}
        <Link to="/admin/categories" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">🏷️</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Manage Categories</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Edit category tree and structure</p>
            </div>
          </div>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            {categoryCount} categories configured
          </div>
        </Link>

        {/* Locations */}
        <Link to="/admin/locations" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">📍</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Manage Locations</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Configure storage locations</p>
            </div>
          </div>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            View and edit locations
          </div>
        </Link>

        {/* Settings */}
        <Link to="/admin/settings" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">⚙️</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">System Settings</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Configure defaults and preferences</p>
            </div>
          </div>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            AI provider, import settings, defaults
          </div>
        </Link>

        {/* Stock Operations */}
        <Link to="/stock-operations" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">📊</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Stock Operations</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Add, remove, adjust stock levels</p>
            </div>
          </div>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            Manage inventory quantities and transactions
          </div>
        </Link>

        {/* Trash */}
        <Link to="/items/deleted" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">🗑️</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Trash</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">View and restore deleted items</p>
            </div>
          </div>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            Recover accidentally deleted items
          </div>
        </Link>

        {/* Duplicate Merge */}
        <Link to="/admin/duplicates" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">🔗</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Merge Duplicates</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Find and merge duplicate items</p>
            </div>
          </div>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            Consolidate similar items and clean up inventory
          </div>
        </Link>

        {/* Database Backup/Restore */}
        <Link to="/admin/backup" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">💾</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Database Backup</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Backup and restore your database</p>
            </div>
          </div>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            {backups.length > 0 ? `${backups.length} backups available` : 'Create and manage database backups'}
          </div>
        </Link>

        {/* AliExpress Bulk Import */}
        <Link to="/admin/aliexpress-import" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">🛒</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">AliExpress Bulk Import</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Import orders with AI categorization</p>
            </div>
          </div>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            Upload AliExpress order history from Chrome extension
          </div>
        </Link>

        {/* Amazon Import */}
        <Link to="/admin/amazon-import" className="block bg-white dark:bg-gray-800 rounded-lg shadow hover:shadow-lg transition-shadow p-6">
          <div className="flex items-center mb-4">
            <div className="text-4xl mr-4">📦</div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Amazon Order Import</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Import order history with AI categorization</p>
            </div>
          </div>
          <div className="text-sm text-gray-600 dark:text-gray-400">
            Upload Amazon order history CSV export
          </div>
        </Link>
      </div>
    </div>
  );
}
