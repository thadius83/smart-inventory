import React, { useState, useEffect } from 'react';
import { reportsApi, itemsApi } from '../services/api';

interface DuplicatePair {
  item1_id: number;
  item1_sku: string;
  item1_title: string;
  item1_qty: number;
  item1_category: string;
  item1_location: string;
  item2_id: number;
  item2_sku: string;
  item2_title: string;
  item2_qty: number;
  item2_category: string;
  item2_location: string;
  similarity_score: number;
}

const DuplicateMerge: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [duplicates, setDuplicates] = useState<DuplicatePair[]>([]);
  const [merging, setMerging] = useState<number | null>(null);
  const [confirmDialog, setConfirmDialog] = useState<{
    show: boolean;
    source: DuplicatePair | null;
    target: 'item1' | 'item2' | null;
  }>({ show: false, source: null, target: null });

  useEffect(() => {
    loadDuplicates();
  }, []);

  const loadDuplicates = async () => {
    setLoading(true);
    try {
      const result = await reportsApi.getPotentialDuplicates(0.8);
      setDuplicates(result);
    } catch (error) {
      console.error('Failed to load duplicates:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleMergeClick = (pair: DuplicatePair, target: 'item1' | 'item2') => {
    setConfirmDialog({ show: true, source: pair, target });
  };

  const confirmMerge = async () => {
    if (!confirmDialog.source || !confirmDialog.target) return;

    const sourceId = confirmDialog.target === 'item1' ? confirmDialog.source.item2_id : confirmDialog.source.item1_id;
    const targetId = confirmDialog.target === 'item1' ? confirmDialog.source.item1_id : confirmDialog.source.item2_id;
    const sourceTitle = confirmDialog.target === 'item1' ? confirmDialog.source.item2_title : confirmDialog.source.item1_title;

    setMerging(sourceId);
    setConfirmDialog({ show: false, source: null, target: null });

    try {
      await itemsApi.merge(sourceId, targetId);
      await loadDuplicates();
    } catch (error) {
      console.error('Failed to merge items:', error);
      alert('Failed to merge items. Please try again.');
    } finally {
      setMerging(null);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-900 text-white p-6">
        <div className="max-w-7xl mx-auto">
          <h1 className="text-3xl font-bold mb-4">Duplicate Item Merge</h1>
          <div className="text-gray-400">Loading duplicates...</div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-900 text-white p-6">
      <div className="max-w-7xl mx-auto">
        <h1 className="text-3xl font-bold mb-4">Duplicate Item Merge</h1>

        {duplicates.length === 0 ? (
          <div className="bg-gray-800 rounded-lg p-6 text-center">
            <p className="text-gray-400">No duplicate items found.</p>
          </div>
        ) : (
          <>
            <div className="mb-4 text-sm text-gray-400">
              Found {duplicates.length} potential duplicate pair(s). Review and merge as needed.
            </div>

            <div className="space-y-4">
              {duplicates.map((pair, idx) => (
                <div key={idx} className="bg-gray-800 rounded-lg p-4">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {/* Item 1 */}
                    <div className="border border-gray-700 rounded p-3">
                      <div className="text-xs text-gray-500 mb-2">Item 1</div>
                      <div className="font-semibold text-blue-400">{pair.item1_sku || 'No SKU'}</div>
                      <div className="text-sm mt-1">{pair.item1_title}</div>
                      <div className="text-xs text-gray-400 mt-2">
                        <div>Category: {pair.item1_category || 'N/A'}</div>
                        <div>Location: {pair.item1_location || 'N/A'}</div>
                        <div>Quantity: {pair.item1_qty}</div>
                      </div>
                      <button
                        onClick={() => handleMergeClick(pair, 'item1')}
                        disabled={merging !== null}
                        className="mt-3 px-3 py-1 bg-green-600 hover:bg-green-700 disabled:bg-gray-600 disabled:cursor-not-allowed rounded text-sm"
                      >
                        Merge Item 2 into this
                      </button>
                    </div>

                    {/* Item 2 */}
                    <div className="border border-gray-700 rounded p-3">
                      <div className="text-xs text-gray-500 mb-2">Item 2</div>
                      <div className="font-semibold text-blue-400">{pair.item2_sku || 'No SKU'}</div>
                      <div className="text-sm mt-1">{pair.item2_title}</div>
                      <div className="text-xs text-gray-400 mt-2">
                        <div>Category: {pair.item2_category || 'N/A'}</div>
                        <div>Location: {pair.item2_location || 'N/A'}</div>
                        <div>Quantity: {pair.item2_qty}</div>
                      </div>
                      <button
                        onClick={() => handleMergeClick(pair, 'item2')}
                        disabled={merging !== null}
                        className="mt-3 px-3 py-1 bg-green-600 hover:bg-green-700 disabled:bg-gray-600 disabled:cursor-not-allowed rounded text-sm"
                      >
                        Merge Item 1 into this
                      </button>
                    </div>
                  </div>

                  <div className="mt-3 text-center text-xs text-gray-500">
                    Similarity: {(pair.similarity_score * 100).toFixed(0)}%
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      {/* Confirmation Dialog */}
      {confirmDialog.show && confirmDialog.source && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
          <div className="bg-gray-800 rounded-lg p-6 max-w-md w-full">
            <h2 className="text-xl font-bold mb-4">Confirm Merge</h2>
            <p className="text-gray-300 mb-4">
              Merge{' '}
              <span className="font-semibold text-blue-400">
                {confirmDialog.target === 'item1'
                  ? confirmDialog.source.item2_title
                  : confirmDialog.source.item1_title}
              </span>
              {' '}into{' '}
              <span className="font-semibold text-green-400">
                {confirmDialog.target === 'item1'
                  ? confirmDialog.source.item1_title
                  : confirmDialog.source.item2_title}
              </span>
              ?
            </p>
            <p className="text-sm text-gray-400 mb-6">
              This will transfer all transactions and delete the source item. This action cannot be undone.
            </p>
            <div className="flex gap-3">
              <button
                onClick={() => setConfirmDialog({ show: false, source: null, target: null })}
                className="flex-1 px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded"
              >
                Cancel
              </button>
              <button
                onClick={confirmMerge}
                className="flex-1 px-4 py-2 bg-red-600 hover:bg-red-700 rounded"
              >
                Merge
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default DuplicateMerge;
