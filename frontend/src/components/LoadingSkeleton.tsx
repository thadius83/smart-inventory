import React from 'react';

interface LoadingSkeletonProps {
  type?: 'table' | 'list' | 'card';
  rows?: number;
}

const LoadingSkeleton: React.FC<LoadingSkeletonProps> = ({ type = 'table', rows = 5 }) => {
  const skeletonClass = "animate-pulse bg-gray-700 dark:bg-gray-600 rounded";

  if (type === 'table') {
    return (
      <div className="space-y-3 p-4">
        {/* Table Header */}
        <div className="grid grid-cols-5 gap-4 pb-3 border-b border-gray-700">
          {[...Array(5)].map((_, i) => (
            <div key={i} className={`h-4 ${skeletonClass}`}></div>
          ))}
        </div>
        {/* Table Rows */}
        {[...Array(rows)].map((_, rowIndex) => (
          <div key={rowIndex} className="grid grid-cols-5 gap-4 py-3">
            {[...Array(5)].map((_, colIndex) => (
              <div key={colIndex} className={`h-4 ${skeletonClass}`}></div>
            ))}
          </div>
        ))}
      </div>
    );
  }

  if (type === 'list') {
    return (
      <div className="space-y-4 p-4">
        {[...Array(rows)].map((_, i) => (
          <div key={i} className="flex items-center space-x-4">
            {/* Image placeholder */}
            <div className={`w-16 h-16 flex-shrink-0 ${skeletonClass}`}></div>
            {/* Content */}
            <div className="flex-1 space-y-2">
              <div className={`h-4 w-3/4 ${skeletonClass}`}></div>
              <div className={`h-3 w-1/2 ${skeletonClass}`}></div>
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (type === 'card') {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 p-4">
        {[...Array(rows)].map((_, i) => (
          <div key={i} className="bg-gray-800 dark:bg-gray-700 rounded-lg p-4 space-y-3">
            <div className={`h-6 w-2/3 ${skeletonClass}`}></div>
            <div className={`h-4 w-full ${skeletonClass}`}></div>
            <div className={`h-4 w-5/6 ${skeletonClass}`}></div>
            <div className={`h-4 w-1/2 ${skeletonClass}`}></div>
          </div>
        ))}
      </div>
    );
  }

  return null;
};

export default LoadingSkeleton;
