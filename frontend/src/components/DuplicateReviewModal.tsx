import { useState } from 'react';
import { ImportPreviewItem } from '../types';

interface DuplicateReviewModalProps {
  duplicates: Array<{ item: ImportPreviewItem; index: number }>;
  onResolve: (resolutions: { [key: number]: 'skip' | 'update' | 'create_new' }) => void;
  onCancel: () => void;
}

export default function DuplicateReviewModal({
  duplicates,
  onResolve,
  onCancel,
}: DuplicateReviewModalProps) {
  const [resolutions, setResolutions] = useState<{ [key: number]: 'skip' | 'update' | 'create_new' }>(
    {}
  );

  const handleResolutionChange = (index: number, resolution: 'skip' | 'update' | 'create_new') => {
    setResolutions((prev) => ({
      ...prev,
      [index]: resolution,
    }));
  };

  const handleBatchAction = (action: 'skip' | 'update' | 'create_new') => {
    const batchResolutions: { [key: number]: 'skip' | 'update' | 'create_new' } = {};
    duplicates.forEach(({ index }) => {
      batchResolutions[index] = action;
    });
    setResolutions(batchResolutions);
  };

  const handleSubmit = () => {
    // Fill in any missing resolutions with 'skip' as default
    const finalResolutions = { ...resolutions };
    duplicates.forEach(({ index }) => {
      if (!finalResolutions[index]) {
        finalResolutions[index] = 'skip';
      }
    });
    onResolve(finalResolutions);
  };

  const getResolutionColor = (resolution?: string) => {
    switch (resolution) {
      case 'skip':
        return 'bg-gray-100 dark:bg-gray-700 border-gray-300 dark:border-gray-600';
      case 'update':
        return 'bg-green-50 dark:bg-green-900/20 border-green-300 dark:border-green-600';
      case 'create_new':
        return 'bg-blue-50 dark:bg-blue-900/20 border-blue-300 dark:border-blue-600';
      default:
        return 'bg-white dark:bg-gray-800 border-gray-200 dark:border-gray-700';
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 dark:bg-opacity-70 flex items-center justify-center z-50 p-4">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl max-w-6xl w-full max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700">
          <h2 className="text-2xl font-bold text-gray-900 dark:text-white">Duplicate Items Detected</h2>
          <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
            {duplicates.length} item{duplicates.length !== 1 ? 's' : ''} already exist in your
            inventory. Choose how to handle each duplicate:
          </p>
        </div>

        {/* Batch Actions */}
        <div className="px-6 py-3 bg-gray-50 dark:bg-gray-700 border-b border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2">
            <span className="text-sm font-medium text-gray-700 dark:text-gray-300">Batch Actions:</span>
            <button
              onClick={() => handleBatchAction('skip')}
              className="px-3 py-1 text-xs bg-gray-200 dark:bg-gray-600 hover:bg-gray-300 dark:hover:bg-gray-500 text-gray-800 dark:text-gray-100 rounded"
            >
              Skip All
            </button>
            <button
              onClick={() => handleBatchAction('update')}
              className="px-3 py-1 text-xs bg-green-200 dark:bg-green-700 hover:bg-green-300 dark:hover:bg-green-600 text-green-800 dark:text-green-100 rounded"
            >
              Update All
            </button>
            <button
              onClick={() => handleBatchAction('create_new')}
              className="px-3 py-1 text-xs bg-blue-200 dark:bg-blue-700 hover:bg-blue-300 dark:hover:bg-blue-600 text-blue-800 dark:text-blue-100 rounded"
            >
              Create New for All
            </button>
          </div>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto px-6 py-4">
          <div className="space-y-4">
            {duplicates.map(({ item, index }) => (
              <div
                key={index}
                className={`border-2 rounded-lg p-4 ${getResolutionColor(resolutions[index])}`}
              >
                <div className="grid grid-cols-2 gap-4">
                  {/* New Item */}
                  <div>
                    <h4 className="font-semibold text-gray-900 dark:text-white mb-2">New Item</h4>
                    <div className="text-sm space-y-1">
                      <p className="font-medium dark:text-gray-100">{item.title}</p>
                      {item.sku && <p className="text-gray-600 dark:text-gray-400">SKU: {item.sku}</p>}
                      <p className="text-gray-600 dark:text-gray-400">Quantity: {item.quantity}</p>
                      <p className="text-gray-600 dark:text-gray-400">Price: ${item.price_per_unit.toFixed(2)}</p>
                      {item.attributes && (
                        <p className="text-gray-600 dark:text-gray-400 text-xs">{item.attributes}</p>
                      )}
                    </div>
                  </div>

                  {/* Existing Item */}
                  <div className="border-l border-gray-200 dark:border-gray-600 pl-4">
                    <h4 className="font-semibold text-gray-900 dark:text-white mb-2">Existing in Inventory</h4>
                    {item.duplicate && (
                      <div className="text-sm space-y-1">
                        <p className="font-medium dark:text-gray-100">{item.duplicate.existing_title}</p>
                        <p className="text-gray-600 dark:text-gray-400">SKU: {item.duplicate.existing_sku}</p>
                        <p className="text-xs text-gray-500 dark:text-gray-400 mt-2">
                          Match: {item.duplicate.match_confidence}
                          <br />
                          {item.duplicate.match_reason}
                        </p>
                      </div>
                    )}
                  </div>
                </div>

                {/* Resolution Options */}
                <div className="mt-4 pt-4 border-t border-gray-200 dark:border-gray-600">
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                    Action:
                  </label>
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleResolutionChange(index, 'skip')}
                      className={`flex-1 px-4 py-2 rounded border-2 text-sm font-medium ${
                        resolutions[index] === 'skip'
                          ? 'bg-gray-200 dark:bg-gray-600 border-gray-400 dark:border-gray-500 text-gray-900 dark:text-gray-100'
                          : 'bg-white dark:bg-gray-800 border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700'
                      }`}
                    >
                      Skip
                      <span className="block text-xs font-normal mt-1">Don't import</span>
                    </button>
                    <button
                      onClick={() => handleResolutionChange(index, 'update')}
                      className={`flex-1 px-4 py-2 rounded border-2 text-sm font-medium ${
                        resolutions[index] === 'update'
                          ? 'bg-green-200 dark:bg-green-700 border-green-400 dark:border-green-600 text-green-900 dark:text-green-100'
                          : 'bg-white dark:bg-gray-800 border-green-300 dark:border-green-600 text-green-700 dark:text-green-300 hover:bg-green-50 dark:hover:bg-green-900/20'
                      }`}
                    >
                      Update
                      <span className="block text-xs font-normal mt-1">Add to existing qty</span>
                    </button>
                    <button
                      onClick={() => handleResolutionChange(index, 'create_new')}
                      className={`flex-1 px-4 py-2 rounded border-2 text-sm font-medium ${
                        resolutions[index] === 'create_new'
                          ? 'bg-blue-200 dark:bg-blue-700 border-blue-400 dark:border-blue-600 text-blue-900 dark:text-blue-100'
                          : 'bg-white dark:bg-gray-800 border-blue-300 dark:border-blue-600 text-blue-700 dark:text-blue-300 hover:bg-blue-50 dark:hover:bg-blue-900/20'
                      }`}
                    >
                      Create New
                      <span className="block text-xs font-normal mt-1">Keep as separate</span>
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-gray-200 dark:border-gray-700 flex justify-end gap-3">
          <button
            onClick={onCancel}
            className="px-4 py-2 bg-gray-200 dark:bg-gray-600 hover:bg-gray-300 dark:hover:bg-gray-500 text-gray-800 dark:text-gray-100 rounded font-medium"
          >
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            className="px-4 py-2 bg-blue-600 dark:bg-blue-700 hover:bg-blue-700 dark:hover:bg-blue-600 text-white rounded font-medium"
          >
            Proceed with {duplicates.length} Resolution{duplicates.length !== 1 ? 's' : ''}
          </button>
        </div>
      </div>
    </div>
  );
}
