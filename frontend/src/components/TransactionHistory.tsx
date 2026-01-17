import { useState, useEffect } from 'react';
import { stockApi } from '../services/api';
import { Transaction } from '../types';
import { formatDateTime } from '../utils/date';

interface TransactionHistoryProps {
  itemId: number;
}

export default function TransactionHistory({ itemId }: TransactionHistoryProps) {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadHistory();
  }, [itemId]);

  const loadHistory = async () => {
    try {
      setLoading(true);
      const data = await stockApi.getHistory(itemId);
      setTransactions(data);
    } catch (error: any) {
      console.error('Failed to load transaction history:', error);
    } finally {
      setLoading(false);
    }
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
      <div className="text-center py-4 text-gray-600 dark:text-gray-400">
        Loading transaction history...
      </div>
    );
  }

  if (transactions.length === 0) {
    return (
      <div className="text-center py-4 text-gray-600 dark:text-gray-400">
        No transaction history yet
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">
        Transaction History ({transactions.length})
      </h4>

      <div className="space-y-2 max-h-96 overflow-y-auto">
        {transactions.map((tx) => (
          <div
            key={tx.id}
            className="border border-gray-200 dark:border-gray-700 rounded-lg p-3 bg-white dark:bg-gray-800"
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
    </div>
  );
}
