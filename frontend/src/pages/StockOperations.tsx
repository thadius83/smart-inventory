import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { itemsApi, stockApi } from '../services/api';
import { Item, Transaction } from '../types';
import StockOperationsModal from '../components/StockOperationsModal';
import { formatDateTime, parseServerDate } from '../utils/date';

export default function StockOperations() {
  const [recentTransactions, setRecentTransactions] = useState<Transaction[]>([]);
  const [lowStockItems, setLowStockItems] = useState<Item[]>([]);
  const [selectedItem, setSelectedItem] = useState<Item | null>(null);
  const [showStockModal, setShowStockModal] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);

      // Load all items to find low stock
      const itemsResponse = await itemsApi.getAll({ page_size: 1000 });

      // Filter low stock items (items with low_stock_threshold set and below threshold)
      const lowStock = itemsResponse.items.filter(item =>
        item.low_stock_threshold && item.quantity_available < item.low_stock_threshold
      );
      setLowStockItems(lowStock);

      // Get ALL recent transactions (including imports)
      const transactions = await stockApi.getRecentTransactions(50);
      setRecentTransactions(transactions);

    } catch (error) {
      console.error('Failed to load data:', error);
      toast.error('Failed to load stock operations data. Please refresh the page.');
    } finally {
      setLoading(false);
    }
  };

  const openStockModal = (item: Item) => {
    setSelectedItem(item);
    setShowStockModal(true);
  };

  const getTypeColor = (type: string) => {
    switch (type) {
      case 'add':
        return 'bg-green-100 dark:bg-green-900/20 text-green-800 dark:text-green-300';
      case 'remove':
        return 'bg-red-100 dark:bg-red-900/20 text-red-800 dark:text-red-300';
      case 'adjust':
        return 'bg-yellow-100 dark:bg-yellow-900/20 text-yellow-800 dark:text-yellow-300';
      case 'reserve':
        return 'bg-purple-100 dark:bg-purple-900/20 text-purple-800 dark:text-purple-300';
      case 'release':
        return 'bg-blue-100 dark:bg-blue-900/20 text-blue-800 dark:text-blue-300';
      case 'transfer':
        return 'bg-gray-100 dark:bg-gray-700 text-gray-800 dark:text-gray-300';
      default:
        return 'bg-gray-100 dark:bg-gray-700 text-gray-800 dark:text-gray-300';
    }
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'add': return '➕';
      case 'remove': return '➖';
      case 'adjust': return '⚖️';
      case 'reserve': return '🔒';
      case 'release': return '🔓';
      case 'transfer': return '📦';
      default: return '•';
    }
  };

  if (loading) {
    return (
      <div className="px-4 py-6">
        <div className="text-center py-12">
          <div className="text-gray-600 dark:text-gray-400">Loading stock operations data...</div>
        </div>
      </div>
    );
  }

  const todaysTransactions = recentTransactions.filter(tx => {
    const txDate = parseServerDate(tx.created_at);
    const today = new Date();
    return txDate.toDateString() === today.toDateString();
  });

  return (
    <div className="px-4 py-6">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-gray-900 dark:text-white">Stock Operations</h2>
        <p className="mt-1 text-sm text-gray-600 dark:text-gray-400">
          Manage inventory, track usage, and view recent stock movements
        </p>
      </div>

      {/* Quick Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6 border border-gray-200 dark:border-gray-700">
          <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-2">Low Stock Items</h3>
          <div className="text-3xl font-bold text-red-600 dark:text-red-400">{lowStockItems.length}</div>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
            Items below threshold
          </p>
        </div>

        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6 border border-gray-200 dark:border-gray-700">
          <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-2">Recent Operations</h3>
          <div className="text-3xl font-bold text-blue-600 dark:text-blue-400">{recentTransactions.length}</div>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
            Last 20 transactions
          </p>
        </div>

        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6 border border-gray-200 dark:border-gray-700">
          <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-2">Today's Activity</h3>
          <div className="text-3xl font-bold text-green-600 dark:text-green-400">
            {todaysTransactions.length}
          </div>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
            Operations today
          </p>
        </div>
      </div>

      {/* Low Stock Items */}
      {lowStockItems.length > 0 && (
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow mb-8 border border-gray-200 dark:border-gray-700">
          <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700">
            <h3 className="text-lg font-medium text-gray-900 dark:text-white">Low Stock Items</h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
              Items that need restocking
            </p>
          </div>
          <div className="p-6">
            <div className="space-y-3">
              {lowStockItems.map(item => (
                <div
                  key={item.id}
                  className="flex items-center justify-between p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-600 rounded-lg"
                >
                  <div className="flex-1">
                    <Link
                      to={`/items?id=${item.id}`}
                      className="font-medium text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300"
                    >
                      {item.title}
                    </Link>
                    <div className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                      SKU: {item.sku} • Stock: {item.quantity_available} / Threshold: {item.low_stock_threshold}
                    </div>
                    {item.category_name && (
                      <div className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                        Category: {item.category_name}
                      </div>
                    )}
                  </div>
                  <button
                    onClick={() => openStockModal(item)}
                    className="ml-4 px-4 py-2 bg-indigo-600 dark:bg-indigo-700 text-white rounded hover:bg-indigo-700 dark:hover:bg-indigo-600 font-medium transition-colors"
                  >
                    Restock
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Recent Transactions */}
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow border border-gray-200 dark:border-gray-700">
        <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700">
          <h3 className="text-lg font-medium text-gray-900 dark:text-white">Recent Transactions</h3>
          <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
            Latest stock movements across all items
          </p>
        </div>
        <div className="p-6">
          {recentTransactions.length === 0 ? (
            <div className="text-center py-8 text-gray-600 dark:text-gray-400">
              No transaction history yet. Start by performing stock operations on your items.
            </div>
          ) : (
            <div className="space-y-2 max-h-96 overflow-y-auto">
              {recentTransactions.map((tx) => (
                <div
                  key={tx.id}
                  className="border border-gray-200 dark:border-gray-700 rounded-lg p-3 bg-gray-50 dark:bg-gray-900/20"
                >
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-1 rounded text-xs font-medium ${getTypeColor(tx.transaction_type)}`}>
                        {getTypeIcon(tx.transaction_type)} {tx.transaction_type.toUpperCase()}
                      </span>
                      <span className={`text-sm font-medium ${tx.quantity_change >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'}`}>
                        {tx.quantity_change >= 0 ? '+' : ''}{tx.quantity_change}
                      </span>
                    </div>
                    <span className="text-xs text-gray-500 dark:text-gray-400">
                      {formatDateTime(tx.created_at)}
                    </span>
                  </div>

                  <div className="mt-2 text-sm text-gray-600 dark:text-gray-400">
                    <div className="flex items-center gap-2">
                      {tx.item_title ? (
                        <>
                          <Link
                            to={`/items?id=${tx.item_id}`}
                            className="font-medium text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300"
                          >
                            {tx.item_title}
                          </Link>
                          {tx.item_sku && (
                            <>
                              <span>•</span>
                              <span className="text-xs text-gray-500 dark:text-gray-400">SKU: {tx.item_sku}</span>
                            </>
                          )}
                        </>
                      ) : (
                        <Link
                          to={`/items?id=${tx.item_id}`}
                          className="font-medium text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300"
                        >
                          Item #{tx.item_id}
                        </Link>
                      )}
                      <span>•</span>
                      <span>Stock: {tx.quantity_before} → {tx.quantity_after}</span>
                    </div>

                    {tx.reason && (
                      <div className="mt-1 text-gray-700 dark:text-gray-300">
                        <strong>Reason:</strong> {tx.reason}
                      </div>
                    )}

                    {tx.notes && (
                      <div className="mt-1 text-gray-600 dark:text-gray-400 text-xs">
                        {tx.notes}
                      </div>
                    )}

                    {tx.location_from_id && tx.location_to_id && (
                      <div className="mt-1 text-xs">
                        Location: {tx.location_from_id} → {tx.location_to_id}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Stock Operations Modal */}
      {showStockModal && selectedItem && (
        <StockOperationsModal
          item={selectedItem}
          onClose={() => {
            setShowStockModal(false);
            setSelectedItem(null);
          }}
          onSuccess={() => {
            loadData();
            setShowStockModal(false);
            setSelectedItem(null);
          }}
        />
      )}
    </div>
  );
}
