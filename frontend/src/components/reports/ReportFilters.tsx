import React from 'react';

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
  | 'potential-duplicates';

interface Props {
  reportType: ReportType;
  setReportType: (type: ReportType) => void;
  months: number;
  setMonths: (months: number) => void;
  threshold: number;
  setThreshold: (threshold: number) => void;
  period: 'month' | 'quarter';
  setPeriod: (period: 'month' | 'quarter') => void;
  minChangePercent: number;
  setMinChangePercent: (percent: number) => void;
  similarityThreshold: number;
  setSimilarityThreshold: (threshold: number) => void;
  onExport: () => void;
}

const ReportFilters: React.FC<Props> = ({
  reportType,
  setReportType,
  months,
  setMonths,
  threshold,
  setThreshold,
  period,
  setPeriod,
  minChangePercent,
  setMinChangePercent,
  similarityThreshold,
  setSimilarityThreshold,
  onExport,
}) => {
  return (
    <div className="flex gap-4 items-center mb-4 flex-wrap">
      <select
        value={reportType}
        onChange={(e) => setReportType(e.target.value as ReportType)}
        className="px-4 py-2 bg-gray-800 border border-gray-700 rounded text-white"
      >
        <option value="most-frequent">Most Frequent Items</option>
        <option value="dead-stock">Dead Stock</option>
        <option value="low-stock">Low Stock / Reorder</option>
        <option value="unclassified">Unclassified Items</option>
        <option value="purchases-by-period">Purchases by Period</option>
        <option value="age-distribution">Age Distribution</option>
        <option value="inventory-value">Inventory Value</option>
        <option value="project-costs">Project Costs</option>
        <option value="price-changes">Price Changes</option>
        <option value="potential-duplicates">Potential Duplicates</option>
      </select>

      {reportType === 'dead-stock' && (
        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Months:</label>
          <input
            type="number"
            value={months}
            onChange={(e) => setMonths(parseInt(e.target.value))}
            min="1"
            max="24"
            className="px-3 py-2 bg-gray-800 border border-gray-700 rounded text-white w-20"
          />
        </div>
      )}

      {reportType === 'low-stock' && (
        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Threshold:</label>
          <input
            type="number"
            value={threshold}
            onChange={(e) => setThreshold(parseInt(e.target.value))}
            min="1"
            max="100"
            className="px-3 py-2 bg-gray-800 border border-gray-700 rounded text-white w-20"
          />
        </div>
      )}

      {reportType === 'purchases-by-period' && (
        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Period:</label>
          <select
            value={period}
            onChange={(e) => setPeriod(e.target.value as 'month' | 'quarter')}
            className="px-3 py-2 bg-gray-800 border border-gray-700 rounded text-white"
          >
            <option value="month">Month</option>
            <option value="quarter">Quarter</option>
          </select>
        </div>
      )}

      {reportType === 'price-changes' && (
        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Min Change %:</label>
          <input
            type="number"
            value={minChangePercent}
            onChange={(e) => setMinChangePercent(parseFloat(e.target.value))}
            min="0"
            max="100"
            step="5"
            className="px-3 py-2 bg-gray-800 border border-gray-700 rounded text-white w-20"
          />
        </div>
      )}

      {reportType === 'potential-duplicates' && (
        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Similarity:</label>
          <input
            type="number"
            value={similarityThreshold}
            onChange={(e) => setSimilarityThreshold(parseFloat(e.target.value))}
            min="0"
            max="1"
            step="0.1"
            className="px-3 py-2 bg-gray-800 border border-gray-700 rounded text-white w-20"
          />
        </div>
      )}

      <button
        onClick={onExport}
        className="ml-auto px-4 py-2 bg-blue-600 hover:bg-blue-700 rounded"
      >
        Export CSV
      </button>
    </div>
  );
};

export default ReportFilters;
