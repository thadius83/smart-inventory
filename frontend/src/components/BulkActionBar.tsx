import React from 'react';

interface BulkActionBarProps {
  selectedCount: number;
  totalCount: number;
  onSelectAll: () => void;
  onClearSelection: () => void;
  onAction: (action: string) => void;
}

const BulkActionBar: React.FC<BulkActionBarProps> = ({
  selectedCount,
  totalCount,
  onSelectAll,
  onClearSelection,
  onAction
}) => {
  return (
    <div className="fixed bottom-0 left-0 right-0 bg-white dark:bg-gray-800 border-t-2 border-indigo-500 dark:border-indigo-600 shadow-lg z-50">
      <div className="px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <span className="text-sm font-medium text-gray-900 dark:text-white">
            {selectedCount} item{selectedCount !== 1 ? 's' : ''} selected
          </span>
          <button
            onClick={onSelectAll}
            className="text-sm text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300"
          >
            Select All ({totalCount})
          </button>
          <button
            onClick={onClearSelection}
            className="text-sm text-gray-600 dark:text-gray-400 hover:text-gray-800 dark:hover:text-gray-300"
          >
            Clear
          </button>
        </div>
        <div className="flex items-center gap-2">
          <select
            onChange={(e) => onAction(e.target.value)}
            value=""
            className="block w-48 px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-indigo-500 focus:border-indigo-500"
          >
            <option value="">Bulk Actions...</option>
            <option value="move-location">Move to Location</option>
            <option value="add-tags">Add Tags</option>
            <option value="remove-tags">Remove Tags</option>
            <option value="update-category">Update Category</option>
            <option value="recategorize">Re-categorize with AI</option>
            <option value="change-inventory">Change Inventory</option>
            <option value="delete">Delete Items</option>
          </select>
        </div>
      </div>
    </div>
  );
};

export default BulkActionBar;
