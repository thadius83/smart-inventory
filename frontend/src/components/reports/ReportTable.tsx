import React, { useState } from 'react';
import api from '../../services/api';
import { formatDateTime } from '../../utils/date';

type ReportType =
  | 'most-frequent'
  | 'dead-stock'
  | 'unclassified'
  | 'purchases-by-period'
  | 'age-distribution'
  | 'low-stock'
  | 'inventory-value'
  | 'project-costs'
  | 'price-changes'
  | 'potential-duplicates'
  | 'backorders'
  | 'reorder';

interface Props {
  reportType: ReportType;
  data: any[];
  specialData: any;
  loading: boolean;
}

const ReportTable: React.FC<Props> = ({ reportType, data, specialData, loading }) => {
  if (loading) {
    return <div className="text-gray-400 p-4">Loading...</div>;
  }

  // Age Distribution
  if (reportType === 'age-distribution' && specialData) {
    return (
      <div>
        <div className="mb-4 p-3 sm:p-4 bg-gray-800 rounded">
          <p className="text-sm text-gray-400 flex flex-col sm:flex-row sm:items-center gap-2">
            <span>Total Items: <span className="text-white font-semibold">{specialData.total_items}</span></span>
            <span>Average Age: <span className="text-white font-semibold">{Math.round(specialData.average_age_days)} days</span></span>
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full bg-gray-800 text-white">
            <thead>
              <tr className="bg-gray-700">
                <th className="px-3 sm:px-4 py-2 text-left">Age Range</th>
                <th className="px-3 sm:px-4 py-2 text-right">Item Count</th>
                <th className="px-3 sm:px-4 py-2 text-right">Total Quantity</th>
              </tr>
            </thead>
            <tbody>
              {specialData.distribution.map((row: any, idx: number) => (
                <tr key={idx} className="border-t border-gray-700 hover:bg-gray-750">
                  <td className="px-3 sm:px-4 py-2">{row.age_range}</td>
                  <td className="px-3 sm:px-4 py-2 text-right">{row.item_count}</td>
                  <td className="px-3 sm:px-4 py-2 text-right">{row.total_quantity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // Inventory Value
  if (reportType === 'inventory-value' && specialData) {
    return (
      <div>
        <div className="mb-4 p-3 sm:p-4 bg-gray-800 rounded">
          <p className="text-sm text-gray-400 flex flex-col sm:flex-row sm:items-center gap-2">
            <span>Total Value: <span className="text-white font-semibold">${specialData.total_value?.toFixed(2) || '0.00'}</span></span>
            <span>Total Items: <span className="text-white font-semibold">{specialData.total_items || 0}</span></span>
            <span>Avg Value: <span className="text-white font-semibold">${specialData.average_item_value?.toFixed(2) || '0.00'}</span></span>
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full bg-gray-800 text-white">
            <thead>
              <tr className="bg-gray-700">
                <th className="px-3 sm:px-4 py-2 text-left">Category</th>
                <th className="px-3 sm:px-4 py-2 text-right">Total Value</th>
                <th className="px-3 sm:px-4 py-2 text-right">Item Count</th>
                <th className="px-3 sm:px-4 py-2 text-right">% of Total</th>
              </tr>
            </thead>
            <tbody>
              {specialData.category_breakdown.map((row: any, idx: number) => (
                <tr key={idx} className="border-t border-gray-700 hover:bg-gray-750">
                  <td className="px-3 sm:px-4 py-2">{row.category}</td>
                  <td className="px-3 sm:px-4 py-2 text-right">${row.total_value.toFixed(2)}</td>
                  <td className="px-3 sm:px-4 py-2 text-right">{row.item_count}</td>
                  <td className="px-3 sm:px-4 py-2 text-right">{row.percentage.toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (data.length === 0) {
    return <div className="text-gray-400 p-4">No data available</div>;
  }

  // Most Frequent
  if (reportType === 'most-frequent') {
    return (
      <div className="overflow-x-auto">
        <table className="min-w-full bg-gray-800 text-white">
          <thead>
            <tr className="bg-gray-700">
              <th className="px-3 sm:px-4 py-2 text-left">SKU</th>
              <th className="px-3 sm:px-4 py-2 text-left">Title</th>
              <th className="px-3 sm:px-4 py-2 text-left">Category</th>
              <th className="px-3 sm:px-4 py-2 text-right">Available</th>
              <th className="px-3 sm:px-4 py-2 text-right">Total Used</th>
              <th className="px-3 sm:px-4 py-2 text-right">Usage Count</th>
            </tr>
          </thead>
          <tbody>
            {data.map((row: any) => (
              <tr key={row.item_id} className="border-t border-gray-700 hover:bg-gray-750">
                <td className="px-3 sm:px-4 py-2">{row.sku}</td>
                <td className="px-3 sm:px-4 py-2">{row.title}</td>
                <td className="px-3 sm:px-4 py-2">{row.category}</td>
                <td className="px-3 sm:px-4 py-2 text-right">{row.available}</td>
                <td className="px-3 sm:px-4 py-2 text-right">{row.total_used}</td>
                <td className="px-3 sm:px-4 py-2 text-right">{row.usage_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  // Dead Stock & Low Stock & Reorder
  if (reportType === 'dead-stock' || reportType === 'low-stock' || reportType === 'reorder') {
    return (
      <div className="overflow-x-auto">
        <table className="min-w-full bg-gray-800 text-white">
        <thead>
          <tr className="bg-gray-700">
            <th className="px-4 py-2 text-left">SKU</th>
            <th className="px-4 py-2 text-left">Title</th>
            <th className="px-4 py-2 text-left">Category</th>
            <th className="px-4 py-2 text-left">Location</th>
            <th className="px-4 py-2 text-right">Available / Total</th>
            <th className="px-4 py-2 text-right">Reserved</th>
            <th className="px-4 py-2 text-left">Last Used</th>
            {reportType === 'dead-stock' && (
              <>
                <th className="px-4 py-2 text-right">Days Since Added</th>
                <th className="px-4 py-2 text-left">Last Used</th>
              </>
            )}
            {(reportType === 'low-stock' || reportType === 'reorder') && (
              <th className="px-4 py-2 text-left">Urgency</th>
            )}
          </tr>
        </thead>
        <tbody>
          {data.map((row: any) => (
            <tr key={row.item_id} className="border-t border-gray-700 hover:bg-gray-750">
              <td className="px-4 py-2">{row.sku}</td>
              <td className="px-4 py-2">
                <a
                  href={row.item_id ? `/items?id=${row.item_id}` : `/items?search=${encodeURIComponent(row.sku || row.title)}`}
                  className="text-blue-300 hover:underline"
                >
                  {row.title}
                </a>
              </td>
              <td className="px-4 py-2">{row.category}</td>
              <td className="px-4 py-2">{row.location}</td>
              <td className="px-4 py-2 text-right">
                {row.quantity_available} / {row.quantity_total ?? '—'}
              </td>
              <td className="px-4 py-2 text-right">{row.quantity_reserved ?? 0}</td>
              <td className="px-4 py-2">
                {row.last_transaction_at ? formatDateTime(row.last_transaction_at) : 'N/A'}
              </td>
              {reportType === 'dead-stock' && (
                <>
                  <td className="px-4 py-2 text-right">{row.days_since_added || 'N/A'}</td>
                  <td className="px-4 py-2">{row.last_used ? formatDateTime(row.last_used) : 'Never'}</td>
                </>
              )}
              {(reportType === 'low-stock' || reportType === 'reorder') && (
                <td className="px-4 py-2">
                  <span className={`px-2 py-1 rounded text-xs ${
                    row.reorder_urgency === 'critical' ? 'bg-red-600' :
                    row.reorder_urgency === 'low' ? 'bg-yellow-600' : 'bg-blue-600'
                  }`}>
                    {row.reorder_urgency}
                  </span>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    );
  }

  // Unclassified
  if (reportType === 'unclassified') {
    return (
      <div className="overflow-x-auto">
        <table className="min-w-full bg-gray-800 text-white">
        <thead>
          <tr className="bg-gray-700">
            <th className="px-4 py-2 text-left">SKU</th>
            <th className="px-4 py-2 text-left">Title</th>
            <th className="px-4 py-2 text-left">Category</th>
            <th className="px-4 py-2 text-left">Location</th>
            <th className="px-4 py-2 text-right">Quantity</th>
          </tr>
        </thead>
        <tbody>
          {data.map((row: any) => (
            <tr key={row.item_id} className="border-t border-gray-700 hover:bg-gray-750">
              <td className="px-4 py-2">{row.sku}</td>
              <td className="px-4 py-2">{row.title}</td>
              <td className="px-4 py-2">
                {row.missing?.category ? (
                  <span className="text-red-400">Missing</span>
                ) : (
                  row.category
                )}
              </td>
              <td className="px-4 py-2">
                {row.missing?.location ? (
                  <span className="text-red-400">Missing</span>
                ) : (
                  row.location
                )}
              </td>
              <td className="px-4 py-2 text-right">{row.quantity_available}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    );
  }

  // Purchases by Period
  if (reportType === 'purchases-by-period') {
    return (
      <div className="overflow-x-auto">
        <table className="min-w-full bg-gray-800 text-white">
        <thead>
          <tr className="bg-gray-700">
            <th className="px-4 py-2 text-left">Period</th>
            <th className="px-4 py-2 text-right">Order Count</th>
            <th className="px-4 py-2 text-right">Total Spent</th>
            <th className="px-4 py-2 text-right">Avg Order Cost</th>
          </tr>
        </thead>
        <tbody>
          {data.map((row: any, idx: number) => (
            <tr key={idx} className="border-t border-gray-700 hover:bg-gray-750">
              <td className="px-4 py-2">{row.period}</td>
              <td className="px-4 py-2 text-right">{row.order_count}</td>
              <td className="px-4 py-2 text-right">${row.total_spent?.toFixed(2) || '0.00'}</td>
              <td className="px-4 py-2 text-right">${row.avg_order_cost?.toFixed(2) || '0.00'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    );
  }

  // Project Costs
  if (reportType === 'project-costs') {
    return (
      <div className="overflow-x-auto">
        <table className="min-w-full bg-gray-800 text-white">
        <thead>
          <tr className="bg-gray-700">
            <th className="px-4 py-2 text-left">Project</th>
            <th className="px-4 py-2 text-right">Unique Items</th>
            <th className="px-4 py-2 text-right">Total Qty Used</th>
            <th className="px-4 py-2 text-right">Estimated Cost</th>
          </tr>
        </thead>
        <tbody>
          {data.map((row: any, idx: number) => (
            <tr key={idx} className="border-t border-gray-700 hover:bg-gray-750">
              <td className="px-4 py-2">{row.project}</td>
              <td className="px-4 py-2 text-right">{row.unique_items}</td>
              <td className="px-4 py-2 text-right">{row.total_quantity_used}</td>
              <td className="px-4 py-2 text-right">${row.estimated_cost?.toFixed(2) || '0.00'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    );
  }

  // Price Changes
  if (reportType === 'price-changes') {
    return (
      <div className="overflow-x-auto">
        <table className="min-w-full bg-gray-800 text-white">
        <thead>
          <tr className="bg-gray-700">
            <th className="px-4 py-2 text-left">SKU</th>
            <th className="px-4 py-2 text-left">Title</th>
            <th className="px-4 py-2 text-right">First Price</th>
            <th className="px-4 py-2 text-right">Latest Price</th>
            <th className="px-4 py-2 text-right">Change %</th>
            <th className="px-4 py-2 text-right">Orders</th>
          </tr>
        </thead>
        <tbody>
          {data.map((row: any, idx: number) => (
            <tr key={idx} className="border-t border-gray-700 hover:bg-gray-750">
              <td className="px-4 py-2">{row.sku}</td>
              <td className="px-4 py-2">{row.title}</td>
              <td className="px-4 py-2 text-right">${row.first_price?.toFixed(2)}</td>
              <td className="px-4 py-2 text-right">${row.latest_price?.toFixed(2)}</td>
              <td className="px-4 py-2 text-right">
                <span className={row.price_change_percent > 0 ? 'text-red-400' : 'text-green-400'}>
                  {row.price_change_percent?.toFixed(1)}%
                </span>
              </td>
              <td className="px-4 py-2 text-right">{row.order_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    );
  }

  // Potential Duplicates
  if (reportType === 'potential-duplicates') {
    const [merging, setMerging] = useState<{[key: string]: boolean}>({});
    const [merged, setMerged] = useState<Set<number>>(new Set());

    const handleMerge = async (sourceId: number, targetId: number, direction: string) => {
      const key = `${sourceId}-${targetId}`;

      if (!confirm(`Merge ${direction}?\n\nThis will:\n- Transfer all transactions, orders, and BOM items\n- Combine quantities\n- Soft-delete the source item\n\nThis cannot be undone.`)) {
        return;
      }

      setMerging(prev => ({ ...prev, [key]: true }));

      try {
        await api.post(`/api/items/${sourceId}/merge`, { target_id: targetId });

        // Mark both items as merged
        setMerged(prev => new Set([...Array.from(prev), sourceId, targetId]));

        alert(`Successfully merged items!`);

        // Refresh page after 1 second
        setTimeout(() => window.location.reload(), 1000);
      } catch (error: any) {
        console.error('Merge failed:', error);
        alert(`Merge failed: ${error.response?.data?.detail || error.message}`);
      } finally {
        setMerging(prev => ({ ...prev, [key]: false }));
      }
    };

    const formatDate = (dateStr: string | null) => {
      if (!dateStr) return 'N/A';
      try {
        const date = new Date(dateStr);
        return date.toLocaleDateString();
      } catch {
        return 'N/A';
      }
    };

    return (
      <div className="overflow-x-auto">
        <table className="min-w-full bg-gray-800 text-white">
          <thead>
            <tr className="bg-gray-700">
              <th className="px-3 sm:px-4 py-2 text-left">Item 1</th>
              <th className="px-3 sm:px-4 py-2 text-left">Item 2</th>
              <th className="px-3 sm:px-4 py-2 text-right">Similarity</th>
              <th className="px-3 sm:px-4 py-2 text-right">Qty 1</th>
              <th className="px-3 sm:px-4 py-2 text-right">Qty 2</th>
              <th className="px-3 sm:px-4 py-2 text-center">Actions</th>
            </tr>
          </thead>
        <tbody>
          {data.map((row: any, idx: number) => {
            const key1 = `${row.item1_id}-${row.item2_id}`;
            const key2 = `${row.item2_id}-${row.item1_id}`;
            const isMerged = merged.has(row.item1_id) || merged.has(row.item2_id);
            const isMerging = merging[key1] || merging[key2];

            return (
              <tr key={idx} className={`border-t border-gray-700 hover:bg-gray-750 ${isMerged ? 'opacity-50' : ''}`}>
                <td className="px-4 py-2">
                  <a
                    href={`/items?id=${row.item1_id}`}
                    className="text-blue-400 hover:text-blue-300 hover:underline text-sm"
                  >
                    {row.item1_sku}
                  </a>
                  <div className="text-xs text-gray-400">{row.item1_title}</div>
                  <div className="text-xs text-gray-500">
                    {row.item1_category} • {row.item1_location}
                  </div>
                  {row.item1_order_number && (
                    <div className="text-xs text-gray-500 mt-1">
                      Order: {row.item1_order_number}
                    </div>
                  )}
                  {row.item1_order_date && (
                    <div className="text-xs text-gray-500">
                      {formatDate(row.item1_order_date)}
                    </div>
                  )}
                </td>
                <td className="px-4 py-2">
                  <a
                    href={`/items?id=${row.item2_id}`}
                    className="text-blue-400 hover:text-blue-300 hover:underline text-sm"
                  >
                    {row.item2_sku}
                  </a>
                  <div className="text-xs text-gray-400">{row.item2_title}</div>
                  <div className="text-xs text-gray-500">
                    {row.item2_category} • {row.item2_location}
                  </div>
                  {row.item2_order_number && (
                    <div className="text-xs text-gray-500 mt-1">
                      Order: {row.item2_order_number}
                    </div>
                  )}
                  {row.item2_order_date && (
                    <div className="text-xs text-gray-500">
                      {formatDate(row.item2_order_date)}
                    </div>
                  )}
                </td>
                <td className="px-4 py-2 text-right">{(row.similarity_score * 100).toFixed(0)}%</td>
                <td className="px-4 py-2 text-right">{row.item1_qty}</td>
                <td className="px-4 py-2 text-right">{row.item2_qty}</td>
                <td className="px-4 py-2">
                  {isMerged ? (
                    <div className="text-xs text-green-400 text-center">✓ Merged</div>
                  ) : (
                    <div className="flex gap-2 justify-center">
                      <button
                        onClick={() => handleMerge(row.item1_id, row.item2_id, '1 → 2')}
                        disabled={isMerging}
                        className="px-2 py-1 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white rounded text-xs"
                        title="Merge Item 1 into Item 2 (keep Item 2)"
                      >
                        {isMerging ? '...' : '1 → 2'}
                      </button>
                      <button
                        onClick={() => handleMerge(row.item2_id, row.item1_id, '2 → 1')}
                        disabled={isMerging}
                        className="px-2 py-1 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-600 text-white rounded text-xs"
                        title="Merge Item 2 into Item 1 (keep Item 1)"
                      >
                        {isMerging ? '...' : '2 → 1'}
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      </div>
    );
  }

  // Backorders
  if (reportType === 'backorders') {
    return (
      <div className="overflow-x-auto">
        <table className="min-w-full bg-gray-800 text-white">
        <thead>
          <tr className="bg-gray-700">
            <th className="px-4 py-2 text-left">Project</th>
            <th className="px-4 py-2 text-left">Item</th>
            <th className="px-4 py-2 text-left">Category</th>
            <th className="px-4 py-2 text-left">Location</th>
            <th className="px-4 py-2 text-right">Needed</th>
            <th className="px-4 py-2 text-right">Allocated</th>
            <th className="px-4 py-2 text-right">In Stock</th>
            <th className="px-4 py-2 text-right">To Order</th>
            <th className="px-4 py-2 text-left">Status</th>
          </tr>
        </thead>
        <tbody>
          {data.map((row: any) => (
            <tr key={row.bom_item_id} className="border-t border-gray-700 hover:bg-gray-750">
              <td className="px-4 py-2">
                <a
                  href={`/projects/${row.project_id}`}
                  className="text-blue-400 hover:text-blue-300 hover:underline"
                >
                  {row.project_name}
                </a>
                <div className="text-xs text-gray-400">{row.project_status}</div>
              </td>
              <td className="px-4 py-2">
                <a
                  href={`/items?id=${row.item_id}`}
                  className="text-blue-400 hover:text-blue-300 hover:underline"
                >
                  {row.item_sku}
                </a>
                <div className="text-xs text-gray-400">{row.item_title}</div>
              </td>
              <td className="px-4 py-2">{row.item_category || '-'}</td>
              <td className="px-4 py-2">{row.item_location || '-'}</td>
              <td className="px-4 py-2 text-right">{row.quantity_needed}</td>
              <td className="px-4 py-2 text-right">{row.quantity_allocated}</td>
              <td className="px-4 py-2 text-right">
                <span className={row.quantity_in_stock === 0 ? 'text-red-400' : ''}>
                  {row.quantity_in_stock}
                </span>
              </td>
              <td className="px-4 py-2 text-right font-semibold text-yellow-400">
                {row.backorder_quantity}
              </td>
              <td className="px-4 py-2">
                {row.quantity_in_stock === 0 && row.quantity_allocated > 0 ? (
                  <span className="px-2 py-1 bg-red-600 rounded text-xs">Backordered</span>
                ) : row.allocation_shortage > 0 ? (
                  <span className="px-2 py-1 bg-yellow-600 rounded text-xs">Need More</span>
                ) : (
                  <span className="px-2 py-1 bg-orange-600 rounded text-xs">Low Stock</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    );
  }

  return null;
};

export default ReportTable;
