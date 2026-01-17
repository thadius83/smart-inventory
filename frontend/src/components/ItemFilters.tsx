import React from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Location, Category, Inventory } from '../types';
import { CategorySelect } from './common/CategorySelect';
import { InventorySelect } from './common/InventorySelect';

interface ItemFiltersProps {
  locations: Location[];
  categories: Category[];
  inventories: Inventory[];
  sortBy: string;
  onSortByChange: (value: string) => void;
  onPageReset: () => void;
}

const ItemFilters: React.FC<ItemFiltersProps> = ({
  locations,
  categories,
  inventories,
  sortBy,
  onSortByChange,
  onPageReset
}) => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const categoryId = searchParams.get('category_id');
  const locationId = searchParams.get('location_id');
  const inventoryId = searchParams.get('inventory_id');

  return (
    <div className="mb-4 bg-white dark:bg-gray-800 rounded-lg shadow p-4">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {/* Inventory Filter */}
        <div>
          <InventorySelect
            value={inventoryId ? Number(inventoryId) : null}
            onChange={(val) => {
              const params = new URLSearchParams(searchParams);
              if (val) {
                params.set('inventory_id', String(val));
              } else {
                params.delete('inventory_id');
              }
              navigate(`/items?${params.toString()}`);
              onPageReset();
            }}
            inventories={inventories}
            label="Inventory"
            showAllOption={true}
            className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
          />
        </div>

        {/* Category Filter */}
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            Category
          </label>
          <CategorySelect
            value={categoryId ? Number(categoryId) : ''}
            onChange={(val) => {
              const params = new URLSearchParams(searchParams);
              if (val) {
                params.set('category_id', String(val));
              } else {
                params.delete('category_id');
              }
              navigate(`/items?${params.toString()}`);
              onPageReset();
            }}
            categories={categories}
            valueType="id"
            placeholder="All Categories"
            className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
          />
        </div>

        {/* Location Filter */}
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            Location
          </label>
          <select
            value={locationId || ''}
            onChange={(e) => {
              const params = new URLSearchParams(searchParams);
              if (e.target.value) {
                params.set('location_id', e.target.value);
              } else {
                params.delete('location_id');
              }
              navigate(`/items?${params.toString()}`);
              onPageReset();
            }}
            className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
          >
            <option value="">All Locations</option>
            {locations.map(loc => (
              <option key={loc.id} value={loc.id}>{loc.name}</option>
            ))}
          </select>
        </div>

        {/* Sort By */}
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            Sort By
          </label>
          <select
            value={sortBy}
            onChange={(e) => {
              const params = new URLSearchParams(searchParams);
              params.set('sort_by', e.target.value);
              navigate(`/items?${params.toString()}`);
              onSortByChange(e.target.value);
              onPageReset();
            }}
            className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
          >
            <option value="newest">Newest First</option>
            <option value="oldest">Oldest First</option>
            <option value="title_asc">Title (A-Z)</option>
            <option value="title_desc">Title (Z-A)</option>
            <option value="quantity_desc">Quantity (High-Low)</option>
            <option value="quantity_asc">Quantity (Low-High)</option>
          </select>
        </div>
      </div>

      {/* Clear Filters Button */}
      {(categoryId || locationId || inventoryId) && (
        <div className="mt-3">
          <button
            onClick={() => {
              navigate('/items');
              onPageReset();
            }}
            className="text-sm text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300"
          >
            Clear all filters
          </button>
        </div>
      )}
    </div>
  );
};

export default ItemFilters;
