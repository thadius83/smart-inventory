import React from 'react';
import { Link } from 'react-router-dom';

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

interface ReportCard {
  id: ReportType;
  title: string;
  description: string;
  icon: string;
  color: string;
}

const reportCards: ReportCard[] = [
  {
    id: 'most-frequent',
    title: 'Most Frequent Items',
    description: 'Items used most often in projects',
    icon: '📊',
    color: 'from-blue-500 to-blue-600'
  },
  {
    id: 'dead-stock',
    title: 'Dead Stock',
    description: 'Items not used recently',
    icon: '💀',
    color: 'from-red-500 to-red-600'
  },
  {
    id: 'low-stock',
    title: 'Low Stock / Reorder',
    description: 'Items below threshold',
    icon: '⚠️',
    color: 'from-yellow-500 to-yellow-600'
  },
  {
    id: 'reorder',
    title: 'Reorder (Out of Stock)',
    description: 'Used items now at zero stock',
    icon: '📦',
    color: 'from-orange-600 to-red-600'
  },
  {
    id: 'unclassified',
    title: 'Unclassified Items',
    description: 'Items without categories',
    icon: '❓',
    color: 'from-gray-500 to-gray-600'
  },
  {
    id: 'purchases-by-period',
    title: 'Purchases by Period',
    description: 'Spending over time',
    icon: '📈',
    color: 'from-green-500 to-green-600'
  },
  {
    id: 'age-distribution',
    title: 'Age Distribution',
    description: 'How old is your inventory',
    icon: '🕐',
    color: 'from-purple-500 to-purple-600'
  },
  {
    id: 'inventory-value',
    title: 'Inventory Value',
    description: 'Total value by category',
    icon: '💰',
    color: 'from-emerald-500 to-emerald-600'
  },
  {
    id: 'project-costs',
    title: 'Project Costs',
    description: 'Cost breakdown by project',
    icon: '🎯',
    color: 'from-indigo-500 to-indigo-600'
  },
  {
    id: 'price-changes',
    title: 'Price Changes',
    description: 'Significant cost fluctuations',
    icon: '💹',
    color: 'from-orange-500 to-orange-600'
  },
  {
    id: 'potential-duplicates',
    title: 'Potential Duplicates',
    description: 'Similar items to merge',
    icon: '🔍',
    color: 'from-pink-500 to-pink-600'
  },
  {
    id: 'backorders',
    title: 'Backorders',
    description: 'Items needed for projects',
    icon: '📦',
    color: 'from-red-500 to-orange-600'
  }
];

const Reports: React.FC = () => {
  return (
    <div className="px-4 py-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">Reports</h1>
        <p className="text-gray-600 dark:text-gray-400 mt-1">Select a report to view analytics</p>
      </div>

      {/* Report Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
        {reportCards.map((card) => (
          <Link
            key={card.id}
            to={`/reports/${card.id}`}
            className={`relative p-4 rounded-lg transition-all transform hover:scale-105 bg-gradient-to-br ${card.color} text-white shadow-lg hover:shadow-xl`}
          >
            <div className="text-3xl mb-2">{card.icon}</div>
            <div className="text-sm font-semibold mb-1">{card.title}</div>
            <div className="text-xs text-white/90">{card.description}</div>
          </Link>
        ))}
      </div>
    </div>
  );
};

export default Reports;
