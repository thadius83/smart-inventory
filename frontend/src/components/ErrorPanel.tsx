import React, { useState } from 'react';

interface ErrorPanelProps {
  error: {
    type?: string;
    message: string;
    suggestion?: string;
    technicalDetails?: string;
  } | null;
  onClose: () => void;
}

const ErrorPanel: React.FC<ErrorPanelProps> = ({ error, onClose }) => {
  const [showDetails, setShowDetails] = useState(false);

  if (!error) return null;

  const getErrorIcon = (type?: string) => {
    switch (type) {
      case 'token_limit_exceeded':
        return '⚠️';
      case 'validation_error':
        return '❌';
      case 'invalid_json':
        return '🔧';
      default:
        return '❗';
    }
  };

  const getErrorColor = (type?: string) => {
    switch (type) {
      case 'token_limit_exceeded':
        return 'bg-yellow-50 dark:bg-yellow-900/20 border-yellow-200 dark:border-yellow-600';
      case 'validation_error':
        return 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-600';
      case 'invalid_json':
        return 'bg-orange-50 dark:bg-orange-900/20 border-orange-200 dark:border-orange-600';
      default:
        return 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-600';
    }
  };

  const getSuggestion = (type?: string, message?: string) => {
    if (type === 'token_limit_exceeded') {
      return 'This order is very large. Try splitting it into smaller batches, or contact support to increase the token limit.';
    }
    if (type === 'invalid_json') {
      return 'The AI returned malformed data. Please try again, or contact support if this persists.';
    }
    if (type === 'validation_error') {
      return 'The data could not be validated. Please check the input format and try again.';
    }
    if (message?.includes('PDF')) {
      return 'Try uploading a different PDF or converting it to text first.';
    }
    return 'Please try again. If the problem persists, contact support.';
  };

  return (
    <div className={`rounded-lg border-2 p-4 mb-4 ${getErrorColor(error.type)}`}>
      <div className="flex items-start justify-between">
        <div className="flex items-start gap-3 flex-1">
          <span className="text-2xl">{getErrorIcon(error.type)}</span>
          <div className="flex-1">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-1">
              {error.type === 'token_limit_exceeded' && 'Response Too Large'}
              {error.type === 'validation_error' && 'Validation Failed'}
              {error.type === 'invalid_json' && 'Parsing Error'}
              {!error.type && 'Error'}
            </h3>
            <p className="text-sm text-gray-700 dark:text-gray-300 mb-2">
              {error.message}
            </p>

            {/* Suggestion */}
            <div className="mt-2 p-3 bg-white dark:bg-gray-800 rounded border border-gray-200 dark:border-gray-600">
              <p className="text-sm font-medium text-gray-900 dark:text-white mb-1">
                💡 Suggested Action:
              </p>
              <p className="text-sm text-gray-700 dark:text-gray-300">
                {error.suggestion || getSuggestion(error.type, error.message)}
              </p>
            </div>

            {/* Technical details (expandable) */}
            {error.technicalDetails && (
              <div className="mt-3">
                <button
                  onClick={() => setShowDetails(!showDetails)}
                  className="text-sm text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300 font-medium"
                >
                  {showDetails ? '▼ Hide' : '▶ Show'} Technical Details
                </button>
                {showDetails && (
                  <pre className="mt-2 p-3 bg-gray-900 text-green-400 text-xs rounded overflow-x-auto font-mono">
                    {error.technicalDetails}
                  </pre>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Close button */}
        <button
          onClick={onClose}
          className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 ml-4"
          aria-label="Close"
        >
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
            <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
          </svg>
        </button>
      </div>
    </div>
  );
};

export default ErrorPanel;
