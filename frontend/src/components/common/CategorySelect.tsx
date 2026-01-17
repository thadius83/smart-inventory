import React from 'react';
import { Category } from '../../types';

interface CategorySelectProps {
  value: string | number;
  onChange: (value: string | number) => void;
  categories: Category[];
  placeholder?: string;
  className?: string;
  required?: boolean;
  valueType?: 'id' | 'name'; // Whether to use category ID or name as value
}

/**
 * Reusable category dropdown component with hierarchical grouping
 * Displays categories as "Parent > Child" format
 */
export const CategorySelect: React.FC<CategorySelectProps> = ({
  value,
  onChange,
  categories,
  placeholder = 'Select category...',
  className = '',
  required = false,
  valueType = 'name' // Default to name for backward compatibility
}) => {
  // Sort categories for consistent display
  const sortedCategories = [...categories].sort((a, b) => a.name.localeCompare(b.name));

  // Get parent categories
  const parentCategories = sortedCategories.filter(cat => !cat.parent_id);

  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const val = e.target.value;
    if (valueType === 'id') {
      onChange(val ? Number(val) : '');
    } else {
      onChange(val);
    }
  };

  return (
    <select
      value={value}
      onChange={handleChange}
      className={className || "w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"}
      required={required}
    >
      <option value="">{placeholder}</option>
      {parentCategories.map(parent => {
        // Get child categories for this parent
        const children = sortedCategories.filter(cat => cat.parent_id === parent.id);

        if (children.length > 0) {
          // Parent with children - create optgroup with parent as first option
          return (
            <optgroup key={parent.id} label={parent.name}>
              <option value={valueType === 'id' ? parent.id : parent.name}>
                All {parent.name}
              </option>
              {children.map(child => (
                <option key={child.id} value={valueType === 'id' ? child.id : child.name}>
                  {parent.name} &gt; {child.name}
                </option>
              ))}
            </optgroup>
          );
        } else {
          // Parent without children - direct option
          return (
            <option key={parent.id} value={valueType === 'id' ? parent.id : parent.name}>
              {parent.name}
            </option>
          );
        }
      })}
    </select>
  );
};

export default CategorySelect;
