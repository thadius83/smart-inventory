import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { reportsApi, inventoriesApi } from '../services/api';
import ReportTable from '../components/reports/ReportTable';
import LoadingSkeleton from '../components/LoadingSkeleton';
import { Inventory } from '../types';

type ReportType =
  | 'most-frequent'
  | 'dead-stock'
  | 'unclassified'
  | 'purchases-by-period'
  | 'age-distribution'
  | 'low-stock'
  | 'reorder'
  | 'inventory-value'
  | 'project-costs'
  | 'price-changes'
  | 'potential-duplicates'
  | 'backorders';

interface ReportConfig {
  title: string;
  description: string;
  icon: string;
}

const reportConfigs: Record<ReportType, ReportConfig> = {
  'most-frequent': {
    title: 'Most Frequent Items',
    description: 'Items used most often in projects',
    icon: '📊'
  },
  'dead-stock': {
    title: 'Dead Stock',
    description: 'Items not used recently',
    icon: '💀'
  },
  'unclassified': {
    title: 'Unclassified Items',
    description: 'Items without categories',
    icon: '❓'
  },
  'purchases-by-period': {
    title: 'Purchases by Period',
    description: 'Spending over time',
    icon: '📈'
  },
  'age-distribution': {
    title: 'Age Distribution',
    description: 'How old is your inventory',
    icon: '🕐'
  },
  'low-stock': {
    title: 'Low Stock / Reorder',
    description: 'Items below threshold',
    icon: '⚠️'
  },
  'reorder': {
    title: 'Reorder (Out of Stock)',
    description: 'Used items now at zero stock',
    icon: '📦'
  },
  'inventory-value': {
    title: 'Inventory Value',
    description: 'Total value by category',
    icon: '💰'
  },
  'project-costs': {
    title: 'Project Costs',
    description: 'Cost breakdown by project',
    icon: '🎯'
  },
  'price-changes': {
    title: 'Price Changes',
    description: 'Significant cost fluctuations',
    icon: '💹'
  },
  'potential-duplicates': {
    title: 'Potential Duplicates',
    description: 'Similar items to merge',
    icon: '🔍'
  },
  'backorders': {
    title: 'Backorders',
    description: 'Items allocated to projects that need ordering',
    icon: '📦'
  }
};

const ReportDetail: React.FC = () => {
  const { reportType } = useParams<{ reportType: ReportType }>();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<any[]>([]);
  const [specialData, setSpecialData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [months, setMonths] = useState(6);
  const [period, setPeriod] = useState<'month' | 'quarter'>('month');
  const [threshold, setThreshold] = useState(10);
  const [minChangePercent, setMinChangePercent] = useState(10);
  const [similarityThreshold, setSimilarityThreshold] = useState(0.8);
  const [inventoryId, setInventoryId] = useState<number | undefined>(undefined);
  const [inventories, setInventories] = useState<Inventory[]>([]);

  const config = reportType ? reportConfigs[reportType as ReportType] : null;

  useEffect(() => {
    if (reportType) {
      loadReport();
    }
  }, [reportType, months, period, threshold, minChangePercent, similarityThreshold, inventoryId]);

  useEffect(() => {
    const loadInventories = async () => {
      try {
        const invs = await inventoriesApi.getAll();
        setInventories(invs);
      } catch (err) {
        console.error('Failed to load inventories', err);
      }
    };
    loadInventories();
  }, []);

  const loadReport = async () => {
    if (!reportType) return;

    setLoading(true);
    setError(null);
    try {
      let result;
      switch (reportType) {
        case 'most-frequent':
          result = await reportsApi.getMostFrequent(20);
          setData(result);
          setSpecialData(null);
          break;
        case 'dead-stock':
          result = await reportsApi.getDeadStock(months);
          setData(result);
          setSpecialData(null);
          break;
        case 'unclassified':
          result = await reportsApi.getUnclassified();
          setData(result);
          setSpecialData(null);
          break;
        case 'purchases-by-period':
          result = await reportsApi.getPurchasesByPeriod(period);
          setData(result);
          setSpecialData(null);
          break;
        case 'age-distribution':
          result = await reportsApi.getAgeDistribution();
          setSpecialData(result);
          setData([]);
          break;
        case 'low-stock':
          result = await reportsApi.getLowStock(threshold, inventoryId);
          setData(result);
          setSpecialData(null);
          break;
        case 'reorder':
          result = await reportsApi.getReorder(inventoryId);
          setData(result);
          setSpecialData(null);
          break;
        case 'inventory-value':
          result = await reportsApi.getInventoryValue();
          setSpecialData(result);
          setData([]);
          break;
        case 'project-costs':
          result = await reportsApi.getProjectCosts();
          setData(result);
          setSpecialData(null);
          break;
        case 'price-changes':
          result = await reportsApi.getPriceChanges(minChangePercent);
          setData(result);
          setSpecialData(null);
          break;
        case 'potential-duplicates':
          result = await reportsApi.getPotentialDuplicates(similarityThreshold);
          setData(result);
          setSpecialData(null);
          break;
        case 'backorders':
          result = await reportsApi.getBackorders();
          setData(result);
          setSpecialData(null);
          break;
      }
    } catch (error: any) {
      console.error('Failed to load report:', error);
      const errorDetails = [
        `Report Type: ${reportType}`,
        `Error: ${error.message || 'Unknown error'}`,
        `Status: ${error.response?.status || 'N/A'}`,
        `Status Text: ${error.response?.statusText || 'N/A'}`,
        `Response: ${JSON.stringify(error.response?.data || {}, null, 2)}`,
      ].join('\n');
      setError(errorDetails);
    } finally {
      setLoading(false);
    }
  };

  const escapeCSV = (value: any): string => {
    if (value === null || value === undefined) return '';
    const str = String(value);
    if (/^[=+\-@]/.test(str)) {
      return `'${str.replace(/"/g, '""')}'`;
    }
    if (/[",\n]/.test(str)) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };

  const exportToCSV = () => {
    const dataToExport = specialData || data;
    if (!dataToExport || dataToExport.length === 0) return;

    const headers = Object.keys(dataToExport[0]);
    const csvHeaders = headers.map(escapeCSV).join(',');
    const csvRows = dataToExport.map((row: any) =>
      headers.map(header => escapeCSV(row[header])).join(',')
    );

    const csvContent = [csvHeaders, ...csvRows].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `${reportType}-${new Date().toISOString().split('T')[0]}.csv`;
    link.click();
  };

  if (!config) {
    return (
      <div className="px-4 py-6">
        <div className="text-center py-12">
          <h3 className="text-lg font-medium text-gray-900 dark:text-white">Report not found</h3>
          <Link to="/reports" className="mt-4 inline-block text-indigo-600 dark:text-indigo-400 hover:underline">
            Back to Reports
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="px-4 py-6">
      {/* Header */}
      <div className="mb-6">
        <Link to="/reports" className="text-sm text-indigo-600 dark:text-indigo-400 hover:underline mb-2 inline-block">
          ← Back to all reports
        </Link>
        <div className="flex items-center gap-3 mb-2">
          <span className="text-4xl">{config.icon}</span>
          <div>
            <h1 className="text-2xl font-bold text-gray-900 dark:text-white">{config.title}</h1>
            <p className="text-gray-600 dark:text-gray-400 mt-1">{config.description}</p>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white dark:bg-gray-800 rounded-lg p-4 mb-6 border border-gray-200 dark:border-gray-700">
        <div className="flex gap-4 items-center flex-wrap">
          <div className="text-sm font-medium text-gray-700 dark:text-gray-300">Filters:</div>

          {reportType === 'dead-stock' && (
            <div className="flex items-center gap-2">
              <label className="text-sm text-gray-600 dark:text-gray-400">Months:</label>
              <input
                type="number"
                value={months}
                onChange={(e) => setMonths(parseInt(e.target.value))}
                min="1"
                max="24"
                className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white w-20"
              />
            </div>
          )}

          {reportType === 'low-stock' && (
            <div className="flex items-center gap-2">
              <label className="text-sm text-gray-600 dark:text-gray-400">Threshold:</label>
              <input
                type="number"
                value={threshold}
                onChange={(e) => setThreshold(parseInt(e.target.value))}
                min="1"
                max="100"
                className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white w-20"
              />
            </div>
          )}

          {(reportType === 'low-stock' || reportType === 'reorder') && (
            <div className="flex items-center gap-2">
              <label className="text-sm text-gray-600 dark:text-gray-400">Inventory:</label>
              <select
                value={inventoryId || ''}
                onChange={(e) => setInventoryId(e.target.value ? parseInt(e.target.value) : undefined)}
                className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
              >
                <option value="">All</option>
                {inventories.map(inv => (
                  <option key={inv.id} value={inv.id}>{inv.name}</option>
                ))}
              </select>
            </div>
          )}

          {reportType === 'reorder' && (
            <div className="text-sm text-gray-500 dark:text-gray-400">
              Out-of-stock items with usage/reservations (no threshold)
            </div>
          )}

          {(reportType === 'low-stock' || reportType === 'reorder') && (
            <div className="flex items-center gap-2">
              <label className="text-sm text-gray-600 dark:text-gray-400">Inventory:</label>
              <input
                type="number"
                value={inventoryId || ''}
                onChange={(e) => setInventoryId(e.target.value ? parseInt(e.target.value) : undefined)}
                min="1"
                className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white w-24"
                placeholder="All"
              />
            </div>
          )}

          {reportType === 'reorder' && (
            <div className="text-sm text-gray-500 dark:text-gray-400">
              Out-of-stock items with usage/reservations (no threshold)
            </div>
          )}

          {reportType === 'purchases-by-period' && (
            <div className="flex items-center gap-2">
              <label className="text-sm text-gray-600 dark:text-gray-400">Period:</label>
              <select
                value={period}
                onChange={(e) => setPeriod(e.target.value as 'month' | 'quarter')}
                className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
              >
                <option value="month">Month</option>
                <option value="quarter">Quarter</option>
              </select>
            </div>
          )}

          {reportType === 'price-changes' && (
            <div className="flex items-center gap-2">
              <label className="text-sm text-gray-600 dark:text-gray-400">Min Change %:</label>
              <input
                type="number"
                value={minChangePercent}
                onChange={(e) => setMinChangePercent(parseFloat(e.target.value))}
                min="0"
                max="100"
                step="5"
                className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white w-20"
              />
            </div>
          )}

          {reportType === 'potential-duplicates' && (
            <div className="flex items-center gap-2">
              <label className="text-sm text-gray-600 dark:text-gray-400">Similarity:</label>
              <input
                type="number"
                value={similarityThreshold}
                onChange={(e) => setSimilarityThreshold(parseFloat(e.target.value))}
                min="0"
                max="1"
                step="0.1"
                className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white w-20"
              />
            </div>
          )}

          <button
            onClick={exportToCSV}
            className="ml-auto px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-md transition-colors"
          >
            Export CSV
          </button>
        </div>
      </div>

      {/* Results */}
      {loading && <LoadingSkeleton rows={5} />}

      {error && (
        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4 mb-4">
          <h3 className="font-semibold text-red-800 dark:text-red-300 mb-2">Error loading report</h3>
          <pre className="text-xs text-red-700 dark:text-red-400 overflow-auto">{error}</pre>
        </div>
      )}

      {!loading && !error && (
        <ReportTable
          reportType={reportType as ReportType}
          data={data}
          specialData={specialData}
          loading={loading}
        />
      )}
    </div>
  );
};

export default ReportDetail;
