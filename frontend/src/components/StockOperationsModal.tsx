import { useState, useEffect } from 'react';
import { stockApi, locationsApi } from '../services/api';
import { Item, Location, StockOperationRequest, ValidationWarning } from '../types';

interface StockOperationsModalProps {
  item: Item;
  onClose: () => void;
  onSuccess: () => void;
}

type OperationType = 'add' | 'remove' | 'adjust' | 'reserve' | 'release' | 'transfer';

export default function StockOperationsModal({ item, onClose, onSuccess }: StockOperationsModalProps) {
  const [operationType, setOperationType] = useState<OperationType>('add');
  const [quantity, setQuantity] = useState<number>(1);
  const [quantityChange, setQuantityChange] = useState<number>(0);
  const [reason, setReason] = useState('');
  const [notes, setNotes] = useState('');
  const [toLocationId, setToLocationId] = useState<number | null>(null);
  const [locations, setLocations] = useState<Location[]>([]);
  const [loading, setLoading] = useState(false);
  const [warnings, setWarnings] = useState<ValidationWarning[]>([]);
  const [showConfirmation, setShowConfirmation] = useState(false);

  useEffect(() => {
    if (operationType === 'transfer') {
      loadLocations();
    }
  }, [operationType]);

  const loadLocations = async () => {
    try {
      const data = await locationsApi.getAll();
      setLocations(data);
    } catch (error) {
      console.error('Failed to load locations:', error);
    }
  };

  const validateOperation = (): ValidationWarning[] => {
    const warnings: ValidationWarning[] = [];

    const effectiveQuantity = operationType === 'adjust' ? Math.abs(quantityChange) : quantity;

    // Check for large change
    if (effectiveQuantity > 50) {
      warnings.push({
        type: 'large_change',
        message: `Large quantity change (${effectiveQuantity} units)`,
        severity: 'warning'
      });
    }

    // Check for negative stock
    if (operationType === 'remove' && item.quantity_available - quantity < 0) {
      warnings.push({
        type: 'negative_stock',
        message: `This will result in negative stock (${item.quantity_available - quantity})`,
        severity: 'warning'
      });
    }

    if (operationType === 'adjust' && quantityChange < 0 && item.quantity_available + quantityChange < 0) {
      warnings.push({
        type: 'negative_stock',
        message: `This will result in negative stock (${item.quantity_available + quantityChange})`,
        severity: 'warning'
      });
    }

    // Check for low stock
    if (item.low_stock_threshold) {
      if (operationType === 'remove' && item.quantity_available - quantity < item.low_stock_threshold) {
        warnings.push({
          type: 'low_stock',
          message: `This will bring stock below threshold (${item.low_stock_threshold})`,
          severity: 'warning'
        });
      }
    }

    return warnings;
  };

  const handleSubmit = async () => {
    const validationWarnings = validateOperation();
    setWarnings(validationWarnings);

    // Show confirmation if there are warnings
    if (validationWarnings.length > 0 && !showConfirmation) {
      setShowConfirmation(true);
      return;
    }

    await executeOperation();
  };

  const executeOperation = async () => {
    setLoading(true);

    try {
      const requestData: StockOperationRequest = {
        quantity: operationType === 'adjust' ? undefined : quantity,
        quantity_change: operationType === 'adjust' ? quantityChange : undefined,
        reason: reason || undefined,
        notes: notes || undefined,
        to_location_id: operationType === 'transfer' ? toLocationId! : undefined
      };

      let response;

      switch (operationType) {
        case 'add':
          response = await stockApi.add(item.id, requestData);
          break;
        case 'remove':
          response = await stockApi.remove(item.id, requestData);
          break;
        case 'adjust':
          response = await stockApi.adjust(item.id, requestData);
          break;
        case 'reserve':
          response = await stockApi.reserve(item.id, requestData);
          break;
        case 'release':
          response = await stockApi.release(item.id, requestData);
          break;
        case 'transfer':
          response = await stockApi.transfer(item.id, requestData);
          break;
      }

      alert(`Success: ${response.message}`);
      onSuccess();
      onClose();
    } catch (error: any) {
      alert(`Operation failed: ${error.response?.data?.detail || error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const getOperationIcon = (type: OperationType) => {
    switch (type) {
      case 'add': return '➕';
      case 'remove': return '➖';
      case 'adjust': return '⚖️';
      case 'reserve': return '🔒';
      case 'release': return '🔓';
      case 'transfer': return '📦';
    }
  };

  const getOperationColor = (type: OperationType) => {
    switch (type) {
      case 'add':
        return operationType === type
          ? 'bg-green-600 dark:bg-green-700 text-white'
          : 'bg-white dark:bg-gray-800 text-green-600 dark:text-green-400 border-green-300 dark:border-green-600 hover:bg-green-50 dark:hover:bg-green-900/20';
      case 'remove':
        return operationType === type
          ? 'bg-red-600 dark:bg-red-700 text-white'
          : 'bg-white dark:bg-gray-800 text-red-600 dark:text-red-400 border-red-300 dark:border-red-600 hover:bg-red-50 dark:hover:bg-red-900/20';
      case 'adjust':
        return operationType === type
          ? 'bg-yellow-600 dark:bg-yellow-700 text-white'
          : 'bg-white dark:bg-gray-800 text-yellow-600 dark:text-yellow-400 border-yellow-300 dark:border-yellow-600 hover:bg-yellow-50 dark:hover:bg-yellow-900/20';
      case 'reserve':
        return operationType === type
          ? 'bg-purple-600 dark:bg-purple-700 text-white'
          : 'bg-white dark:bg-gray-800 text-purple-600 dark:text-purple-400 border-purple-300 dark:border-purple-600 hover:bg-purple-50 dark:hover:bg-purple-900/20';
      case 'release':
        return operationType === type
          ? 'bg-blue-600 dark:bg-blue-700 text-white'
          : 'bg-white dark:bg-gray-800 text-blue-600 dark:text-blue-400 border-blue-300 dark:border-blue-600 hover:bg-blue-50 dark:hover:bg-blue-900/20';
      case 'transfer':
        return operationType === type
          ? 'bg-gray-600 dark:bg-gray-700 text-white'
          : 'bg-white dark:bg-gray-800 text-gray-600 dark:text-gray-400 border-gray-300 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-700';
    }
  };

  const renderOperationForm = () => {
    switch (operationType) {
      case 'add':
      case 'remove':
      case 'reserve':
      case 'release':
        return (
          <div className="mb-4">
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Quantity
            </label>
            <input
              type="number"
              min="1"
              value={quantity}
              onChange={(e) => setQuantity(parseInt(e.target.value) || 1)}
              className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
            />
          </div>
        );

      case 'adjust':
        return (
          <div className="mb-4">
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Quantity Change (+ or -)
            </label>
            <input
              type="number"
              value={quantityChange}
              onChange={(e) => setQuantityChange(parseInt(e.target.value) || 0)}
              className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
              placeholder="e.g., +5 or -3"
            />
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
              Current: {item.quantity_available} → New: {item.quantity_available + quantityChange}
            </p>
          </div>
        );

      case 'transfer':
        return (
          <div className="mb-4">
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Transfer To Location
            </label>
            <select
              value={toLocationId || ''}
              onChange={(e) => setToLocationId(parseInt(e.target.value))}
              className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
            >
              <option value="">Select location...</option>
              {locations.filter(loc => loc.id !== item.location_id).map(loc => (
                <option key={loc.id} value={loc.id}>{loc.name}</option>
              ))}
            </select>
          </div>
        );
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 dark:bg-opacity-70 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700">
          <h2 className="text-2xl font-bold text-gray-900 dark:text-white">Stock Operations</h2>
          <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
            {item.title} (Available: {item.quantity_available}, Reserved: {item.quantity_reserved})
          </p>
        </div>

        {/* Operation Type Selector */}
        <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700">
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">
            Select Operation:
          </label>
          <div className="grid grid-cols-2 gap-2">
            {(['add', 'remove', 'adjust', 'reserve', 'release', 'transfer'] as OperationType[]).map((type) => (
              <button
                key={type}
                onClick={() => {
                  setOperationType(type);
                  setShowConfirmation(false);
                  setWarnings([]);
                }}
                className={`px-4 py-3 rounded border-2 text-sm font-medium transition-colors ${getOperationColor(type)}`}
              >
                <span className="mr-2">{getOperationIcon(type)}</span>
                {type.charAt(0).toUpperCase() + type.slice(1)}
              </button>
            ))}
          </div>
        </div>

        {/* Operation Form */}
        <div className="px-6 py-4">
          {renderOperationForm()}

          <div className="mb-4">
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Reason (Optional)
            </label>
            <input
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
              placeholder="e.g., Restocking order, Used in project X"
            />
          </div>

          <div className="mb-4">
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Notes (Optional)
            </label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={2}
              className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
              placeholder="Additional details..."
            />
          </div>

          {/* Warnings */}
          {warnings.length > 0 && (
            <div className="mb-4 p-3 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-600 rounded">
              <h4 className="text-sm font-medium text-yellow-800 dark:text-yellow-300 mb-2">Warnings:</h4>
              <ul className="text-sm text-yellow-700 dark:text-yellow-400 space-y-1">
                {warnings.map((warning, index) => (
                  <li key={index}>• {warning.message}</li>
                ))}
              </ul>
            </div>
          )}

          {showConfirmation && (
            <div className="mb-4 p-3 bg-orange-50 dark:bg-orange-900/20 border border-orange-200 dark:border-orange-600 rounded">
              <p className="text-sm text-orange-800 dark:text-orange-300">
                Are you sure you want to proceed despite the warnings?
              </p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-gray-200 dark:border-gray-700 flex justify-end gap-3">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-gray-200 dark:bg-gray-600 hover:bg-gray-300 dark:hover:bg-gray-500 text-gray-800 dark:text-gray-100 rounded font-medium"
          >
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            disabled={loading || (operationType === 'transfer' && !toLocationId)}
            className="px-4 py-2 bg-blue-600 dark:bg-blue-700 hover:bg-blue-700 dark:hover:bg-blue-600 text-white rounded font-medium disabled:bg-gray-400 dark:disabled:bg-gray-600 disabled:cursor-not-allowed"
          >
            {loading ? 'Processing...' : showConfirmation ? 'Confirm Operation' : 'Execute Operation'}
          </button>
        </div>
      </div>
    </div>
  );
}
