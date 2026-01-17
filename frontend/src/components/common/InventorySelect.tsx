import React from 'react';
import { Inventory } from '../../types';

interface InventorySelectProps {
  value: number | null | undefined;
  onChange: (value: number | null) => void;
  inventories: Inventory[];
  showAllOption?: boolean;
  label?: string;
  required?: boolean;
  className?: string;
}

/**
 * Reusable inventory dropdown component
 * Handles null/undefined values and optional "All Inventories" option
 */
export const InventorySelect: React.FC<InventorySelectProps> = ({
  value,
  onChange,
  inventories,
  showAllOption = false,
  label,
  required = false,
  className = ''
}) => {
  return (
    <div>
      {label && (
        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          {label}
          {required && <span className="text-red-500 ml-1">*</span>}
        </label>
      )}
      <select
        value={value || ''}
        onChange={(e) => onChange(e.target.value ? parseInt(e.target.value) : null)}
        className={className || "w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"}
        required={required}
      >
        {showAllOption && <option value="">All Inventories</option>}
        {!showAllOption && !required && <option value="">Select inventory...</option>}
        {inventories.map(inv => (
          <option key={inv.id} value={inv.id}>
            {inv.icon && `${inv.icon} `}{inv.name}
          </option>
        ))}
      </select>
    </div>
  );
};

export default InventorySelect;
