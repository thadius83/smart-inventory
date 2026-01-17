import React from 'react';

interface ProgressIndicatorProps {
  step: string;
  details?: {
    tokensUsed?: number;
    tokensLimit?: number;
    itemsFound?: number;
    duration?: number;
  };
}

const ProgressIndicator: React.FC<ProgressIndicatorProps> = ({ step, details }) => {
  return (
    <div className="bg-blue-50 dark:bg-blue-900/20 border-2 border-blue-200 dark:border-blue-600 rounded-lg p-4 mb-4">
      <div className="flex items-center gap-3">
        {/* Spinner */}
        <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-blue-600 dark:border-blue-400"></div>

        <div className="flex-1">
          <p className="text-sm font-medium text-blue-900 dark:text-blue-100">
            {step}
          </p>

          {/* Progress details */}
          {details && (
            <div className="mt-2 flex gap-4 text-xs text-blue-700 dark:text-blue-300">
              {details.tokensUsed !== undefined && details.tokensLimit && (
                <div className="flex items-center gap-1">
                  <span className="font-mono">
                    {details.tokensUsed.toLocaleString()}/{details.tokensLimit.toLocaleString()} tokens
                  </span>
                  <span className="text-blue-500 dark:text-blue-400">
                    ({Math.round((details.tokensUsed / details.tokensLimit) * 100)}%)
                  </span>
                </div>
              )}

              {details.itemsFound !== undefined && (
                <div className="flex items-center gap-1">
                  <span>📦</span>
                  <span>{details.itemsFound} items found</span>
                </div>
              )}

              {details.duration !== undefined && (
                <div className="flex items-center gap-1">
                  <span>⏱️</span>
                  <span>{details.duration.toFixed(1)}s</span>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ProgressIndicator;
