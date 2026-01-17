import { useState, useEffect, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { amazonApi, inventoriesApi, categoriesApi } from '../services/api';
import type { Inventory, Category } from '../types';
import { getPlaceholderImage } from '../utils/placeholderImages';
import DuplicateReviewModal from '../components/DuplicateReviewModal';

type Phase = 'upload' | 'processing' | 'preview';

interface JobStatus {
  job_id: string;
  status: string;
  current_stage: string | null;
  progress_percentage: number;
  items_processed: number;
  total_items: number;
  items_skipped: number;
  items_imported: number;
  items_failed: number;
  created_at: string;
  completed_at: string | null;
  error: string | null;
  force_reprocess: boolean;
  system_locked: boolean;
}

export default function AmazonImport() {
  const [phase, setPhase] = useState<Phase>('upload');
  const [file, setFile] = useState<File | null>(null);
  const [forceReprocess, setForceReprocess] = useState(false);
  const [enableWriteLock, setEnableWriteLock] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<JobStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [previewData, setPreviewData] = useState<any | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [selectedIndices, setSelectedIndices] = useState<number[]>([]);
  const [executing, setExecuting] = useState(false);
  const [inventories, setInventories] = useState<Inventory[]>([]);
  const [selectedInventoryId, setSelectedInventoryId] = useState<number>(1);
  const [itemInventories, setItemInventories] = useState<Record<number, number>>({});
  const [categories, setCategories] = useState<Category[]>([]);
  const [itemCategories, setItemCategories] = useState<Record<number, number | null>>({});
  const [showDuplicateModal, setShowDuplicateModal] = useState(false);
  const [conflictResolutions, setConflictResolutions] = useState<Record<number, 'skip' | 'update' | 'create_new'>>({});
  const [importResult, setImportResult] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [approvedParents, setApprovedParents] = useState<Set<string>>(new Set());
  const [editedParentNames, setEditedParentNames] = useState<Record<string, string>>({});

  const sortedCategories = useMemo(() => {
    const grouped = categories.reduce<Record<number, Category[]>>((acc, cat) => {
      const pid = cat.parent_id ?? 0;
      acc[pid] = acc[pid] || [];
      acc[pid].push(cat);
      return acc;
    }, {});

    Object.values(grouped).forEach(list => list.sort((a, b) => a.name.localeCompare(b.name)));

    const parents = grouped[0] || [];
    const ordered: Category[] = [];
    parents.forEach((parent) => {
      ordered.push(parent);
      const children = grouped[parent.id] || [];
      ordered.push(...children);
    });

    Object.entries(grouped).forEach(([pid, list]) => {
      if (pid !== '0' && !parents.find(p => p.id === Number(pid))) {
        ordered.push(...list);
      }
    });

    return ordered;
  }, [categories]);

  // Status polling effect (faster, ensures we catch intermediate stages)
  useEffect(() => {
    if (phase === 'processing' && jobId) {
      let interval: any = null;
      const poll = async () => {
        try {
          const status = await amazonApi.getStatus(jobId);
          setJobStatus(status);

          if (status.status === 'preview_ready') {
            setPhase('preview');
            clearInterval(interval);
          } else if (status.status === 'failed') {
            // If cancelled by user, show success message briefly then return to upload
            if (status.error === 'Cancelled by user') {
              setImportResult({ type: 'success', message: 'Import cancelled successfully' });
              setTimeout(() => {
                resetToUpload();
                setImportResult(null);
              }, 2000);
            } else {
              setError(status.error || 'Import failed');
              resetToUpload();
            }
            clearInterval(interval);
          }
        } catch (err: any) {
          console.error('Status polling error:', err);
          setError(err.message);
          clearInterval(interval);
        }
      };
      // initial quick poll, then every second
      poll();
      interval = setInterval(poll, 1000);
      return () => clearInterval(interval);
    }
  }, [phase, jobId]);

  // Preview loading effect
  useEffect(() => {
    if (phase === 'preview' && jobId && !previewData) {
      loadPreview();
    }
  }, [phase, jobId]);

  // Load inventories and categories on mount
  useEffect(() => {
    const loadData = async () => {
      try {
        const [invs, cats] = await Promise.all([
          inventoriesApi.getAll(),
          categoriesApi.getAll()
        ]);

        setInventories(invs);
        setCategories(cats);

        if (invs.length > 0) {
          const defaultInv = invs.find(inv => inv.is_default) || invs[0];
          setSelectedInventoryId(defaultInv.id);
        }
      } catch (err) {
        console.error('Failed to load data:', err);
      }
    };
    loadData();
  }, []);

  const loadPreview = async () => {
    if (!jobId) return;

    try {
      setLoadingPreview(true);
      setError(null);
      const response = await amazonApi.getPreview(jobId);
      setPreviewData(response.preview_data);

      // Auto-approve all suggested parent categories by default
      if (response.preview_data.suggested_new_parents && response.preview_data.suggested_new_parents.length > 0) {
        const autoApproved = new Set<string>(response.preview_data.suggested_new_parents.map((p: any) => p.name));
        setApprovedParents(autoApproved);
      }

      // Select only non-duplicate items by default
      if (response.preview_data.items) {
        const nonDuplicateIndices: number[] = [];
        const inventoryMap: Record<number, number> = {};
        const categoryMap: Record<number, number | null> = {};

        response.preview_data.items.forEach((item: any, idx: number) => {
          if (!item.is_duplicate) {
            nonDuplicateIndices.push(idx);
          }
          inventoryMap[idx] = selectedInventoryId;
          // Only pre-select category for non-duplicates; duplicates show AI suggestion
          categoryMap[idx] = item.is_duplicate ? null : (item.category_id ?? null);
        });

        setSelectedIndices(nonDuplicateIndices);
        setItemInventories(inventoryMap);
        setItemCategories(categoryMap);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
      resetToUpload();
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFile = e.target.files?.[0];
    if (selectedFile) {
      if (!selectedFile.name.endsWith('.csv')) {
        setError('Please select a CSV file');
        return;
      }
      setFile(selectedFile);
      setError(null);
    }
  };

  const handleUpload = async () => {
    if (!file) {
      setError('Please select a file');
      return;
    }

    try {
      setUploading(true);
      setError(null);
      // Show processing UI immediately with a placeholder status
      setPhase('processing');
      setJobStatus({
        job_id: 'uploading',
        status: 'pending',
        current_stage: 'loading',
        progress_percentage: 0,
        items_processed: 0,
        total_items: 0,
        items_skipped: 0,
        items_imported: 0,
        items_failed: 0,
        created_at: new Date().toISOString(),
        completed_at: null,
        error: null,
        force_reprocess: forceReprocess,
        system_locked: enableWriteLock
      });

      const formData = new FormData();
      formData.append('file', file);
      formData.append('force_reprocess', forceReprocess.toString());
      formData.append('enable_write_lock', enableWriteLock.toString());
      formData.append('inventory_id', selectedInventoryId.toString());

      const response = await amazonApi.upload(formData);

      setJobId(response.job_id);
      setJobStatus({
        job_id: response.job_id,
        status: response.status || 'categorizing',
        current_stage: response.current_stage || 'categorization',
        progress_percentage: response.progress_percentage ?? 0,
        items_processed: response.items_processed ?? 0,
        total_items: response.total_items ?? 0,
        items_skipped: response.items_skipped ?? 0,
        items_imported: 0,
        items_failed: 0,
        created_at: new Date().toISOString(),
        completed_at: null,
        error: null,
        force_reprocess: forceReprocess,
        system_locked: enableWriteLock
      });
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message);
      // Reset phase/state on upload failure
      resetToUpload();
    } finally {
      setUploading(false);
    }
  };

  const handleExecuteImport = async (resolutionsOverride?: Record<number, 'skip' | 'update' | 'create_new'>) => {
    if (!jobId || !previewData?.items) return;
    setImportResult(null);
    const selected = selectedIndices.length > 0 ? selectedIndices : [];

    const duplicates = selected
      .map(idx => ({ item: previewData.items[idx], index: idx }))
      .filter(({ item }) => item.is_duplicate);

    const resolutions = resolutionsOverride || conflictResolutions;

    if (duplicates.length > 0 && Object.keys(resolutions).length === 0) {
      setShowDuplicateModal(true);
      return;
    }

    try {
      setExecuting(true);
      setError(null);

      const payloadItems = previewData.items.map((item: any, idx: number) => {
        const categoryOverride = itemCategories[idx];
        const fallbackCategory =
          categoryOverride !== undefined
            ? categoryOverride
            : item.existing_category_id ||
              item.duplicate?.category_id || // prefer original item's category if present
              item.category_id || null;
        const fallbackInventory = itemInventories[idx] ?? item.existing_inventory_id ?? selectedInventoryId;
        return {
          ...item,
          selected: selectedIndices.includes(idx),
          inventory_id: fallbackInventory,
          category_id: fallbackCategory,
          existing_category_id: item.existing_category_id ?? item.category_id ?? null,
          existing_inventory_id: item.existing_inventory_id ?? item.inventory_id ?? null
        };
      });

      // Build approved parents list from preview with edited names
      const approvedParentsList = previewData?.suggested_new_parents
        ?.filter((p: any) => approvedParents.has(p.name))
        .map((p: any) => ({
          name: editedParentNames[p.name] || p.name,
          description: p.description
        })) || [];

      const result = await amazonApi.execute(jobId, {
        items: payloadItems,
        conflict_resolutions: resolutions,
        approved_parents: approvedParentsList.length > 0 ? approvedParentsList : undefined
      });

      let message = `Import completed!\nCreated: ${result.items_created}\nUpdated: ${result.items_updated}\nFailed: ${result.items_failed}`;
      if (result.items_failed > 0 && result.errors?.length) {
        message += '\n\nErrors:\n' + result.errors.join('\n');
      }

      setImportResult({ type: 'success', message });
      // Keep the preview on screen so the message is visible; user can go back to upload manually
      setConflictResolutions(resolutions);
      setApprovedParents(new Set());
      setEditedParentNames({});
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Import failed');
      setImportResult({
        type: 'error',
        message: err.response?.data?.detail || err.message || 'Import failed'
      });
    } finally {
      setExecuting(false);
    }
  };

  const resetToUpload = () => {
    setPhase('upload');
    setJobId(null);
    setJobStatus(null);
    setPreviewData(null);
    setSelectedIndices([]);
    setItemInventories({});
    setItemCategories({});
    setConflictResolutions({});
    setApprovedParents(new Set());
    setEditedParentNames({});
    setImportResult(null);
    setError(null);
  };

  const getStageLabel = (stage: string | null) => {
    switch (stage) {
      case 'categorization':
        return 'AI Categorization & Image Fetching';
      case 'preview':
        return 'Generating Preview';
      default:
        return 'Processing';
    }
  };

  return (
    <div className="px-4 py-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <Link to="/admin" className="text-blue-600 dark:text-blue-400 hover:underline mb-2 inline-block">
          ← Back to Admin
        </Link>
        <h1 className="text-3xl font-bold text-gray-900 dark:text-white">Amazon Order History Import</h1>
        <p className="mt-2 text-gray-600 dark:text-gray-400">
          Import orders from Amazon with AI categorization
        </p>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="mb-6 bg-red-50 dark:bg-red-900/20 border border-red-300 dark:border-red-700 rounded-lg p-4">
          <div className="flex items-center">
            <div className="text-red-600 dark:text-red-400 mr-2">❌</div>
            <div className="text-red-800 dark:text-red-200">{error}</div>
          </div>
        </div>
      )}

      {/* Phase 1: Upload */}
      {phase === 'upload' && (
        <div className="space-y-6">
          {/* Upload Form */}
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
            <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">Upload CSV File</h2>

            {/* File Input */}
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Select CSV file from Amazon order history
              </label>
              <input
                type="file"
                accept=".csv"
                onChange={handleFileChange}
                className="block w-full text-sm text-gray-900 dark:text-white bg-gray-50 dark:bg-gray-700 rounded-lg border border-gray-300 dark:border-gray-600 cursor-pointer focus:outline-none"
              />
              {file && (
                <p className="mt-2 text-sm text-gray-600 dark:text-gray-400">
                  Selected: {file.name} ({(file.size / 1024).toFixed(1)} KB)
                </p>
              )}
            </div>

            {/* Inventory Selection */}
            <div className="mb-6">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Destination Inventory
              </label>
              <select
                value={selectedInventoryId}
                onChange={(e) => setSelectedInventoryId(parseInt(e.target.value))}
                className="w-full px-3 py-2 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-lg text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                {inventories.map((inv) => (
                  <option key={inv.id} value={inv.id}>
                    {inv.name} {inv.is_default && '(Default)'}
                  </option>
                ))}
              </select>
              <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
                Items will be imported into this inventory
              </p>
            </div>

            {/* Options */}
            <div className="mb-6 space-y-3">
              <label className="flex items-center">
                <input
                  type="checkbox"
                  checked={forceReprocess}
                  onChange={(e) => setForceReprocess(e.target.checked)}
                  className="w-4 h-4 text-blue-600 bg-gray-100 border-gray-300 rounded focus:ring-blue-500 dark:focus:ring-blue-600 dark:ring-offset-gray-800 focus:ring-2 dark:bg-gray-700 dark:border-gray-600"
                />
                <span className="ml-2 text-sm text-gray-700 dark:text-gray-300">
                  Force reprocess (re-categorize existing items)
                </span>
              </label>

              <label className="flex items-center">
                <input
                  type="checkbox"
                  checked={enableWriteLock}
                  onChange={(e) => setEnableWriteLock(e.target.checked)}
                  className="w-4 h-4 text-blue-600 bg-gray-100 border-gray-300 rounded focus:ring-blue-500 dark:focus:ring-blue-600 dark:ring-offset-gray-800 focus:ring-2 dark:bg-gray-700 dark:border-gray-600"
                />
                <span className="ml-2 text-sm text-gray-700 dark:text-gray-300">
                  Enable write-lock (prevent concurrent writes during import)
                </span>
              </label>
            </div>

            {/* Upload Button */}
            <button
              onClick={handleUpload}
              disabled={!file || uploading}
              className="w-full px-4 py-3 bg-green-600 hover:bg-green-700 disabled:bg-gray-400 disabled:cursor-not-allowed text-white rounded font-medium transition-colors"
            >
              {uploading ? 'Uploading...' : 'Start Import'}
            </button>
          </div>

          {/* Chrome Extension Info */}
          <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-300 dark:border-blue-700 rounded-lg p-6">
            <div className="flex items-start">
              <div className="text-3xl mr-4">🔌</div>
              <div className="flex-1">
                <h2 className="text-xl font-bold text-blue-900 dark:text-blue-200 mb-2">
                  Chrome Extension Recommended
                </h2>
                <p className="text-blue-800 dark:text-blue-300 mb-3">
                  Use the Amazon Order History Reporter extension to easily export your order history as CSV.
                </p>
                <a
                  href="https://chromewebstore.google.com/detail/amazon-order-history-repo/mgkilgclilajckgnedgjgnfdokkgnibi?hl=en"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-block px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded font-medium transition-colors"
                >
                  Install Chrome Extension →
                </a>
                <p className="text-xs text-blue-700 dark:text-blue-400 mt-3">
                  Alternatively, you can manually download CSV from Amazon's order history page.
                </p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Phase 2: Processing */}
      {phase === 'processing' && jobStatus && (
        <div className="space-y-6">
          {/* Write Lock Warning */}
          {jobStatus.system_locked && (
            <div className="bg-red-50 dark:bg-red-900/20 border-2 border-red-500 dark:border-red-700 rounded-lg p-4">
              <div className="flex items-start">
                <div className="text-2xl mr-3">🔒</div>
                <div>
                  <h3 className="text-lg font-bold text-red-900 dark:text-red-200 mb-1">
                    System locked - Bulk import in progress ({jobStatus.progress_percentage.toFixed(0)}%)
                  </h3>
                  <p className="text-sm text-red-800 dark:text-red-300">
                    Write operations are temporarily disabled until this import finishes.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Progress Card */}
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Processing Import</h2>
              <button
                onClick={async () => {
                  if (!jobId) return;
                  try {
                    await amazonApi.cancel(jobId);
                    // Polling will detect the cancellation and show success message
                  } catch (err: any) {
                    setImportResult({ type: 'error', message: err.response?.data?.detail || err.message || 'Cancel failed' });
                  }
                }}
                className="px-3 py-1 bg-red-600 hover:bg-red-700 text-white text-sm rounded transition-colors"
              >
                Cancel
              </button>
            </div>

            {/* Stage Indicator */}
            <div className="mb-4">
              <div className="flex items-center justify-between text-sm text-gray-600 dark:text-gray-400 mb-2">
                <span>Current Stage: <strong className="text-gray-900 dark:text-white">{getStageLabel(jobStatus.current_stage)}</strong></span>
                <span>{jobStatus.items_processed} / {jobStatus.total_items} ({jobStatus.progress_percentage.toFixed(1)}%)</span>
              </div>

              {/* Progress Bar */}
              <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-4">
                <div
                  className="bg-blue-600 h-4 rounded-full transition-all duration-300 ease-in-out flex items-center justify-end pr-2"
                  style={{ width: `${jobStatus.progress_percentage}%` }}
                >
                  {jobStatus.progress_percentage > 10 && (
                    <span className="text-xs text-white font-medium">
                      {jobStatus.progress_percentage.toFixed(0)}%
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Stats */}
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mt-6">
              <div className="bg-gray-50 dark:bg-gray-700 rounded-lg p-3">
                <div className="text-xs text-gray-600 dark:text-gray-400">Total Items</div>
                <div className="text-2xl font-bold text-gray-900 dark:text-white">{jobStatus.total_items}</div>
              </div>
              <div className="bg-gray-50 dark:bg-gray-700 rounded-lg p-3">
                <div className="text-xs text-gray-600 dark:text-gray-400">Processed</div>
                <div className="text-2xl font-bold text-blue-600 dark:text-blue-400">{jobStatus.items_processed}</div>
              </div>
              <div className="bg-gray-50 dark:bg-gray-700 rounded-lg p-3">
                <div className="text-xs text-gray-600 dark:text-gray-400">Skipped</div>
                <div className="text-2xl font-bold text-yellow-600 dark:text-yellow-400">{jobStatus.items_skipped}</div>
              </div>
            </div>

            {/* Cancel feedback */}
            {importResult && (
              <div className={`mt-4 p-4 rounded-lg ${importResult.type === 'success' ? 'bg-green-50 border border-green-300 text-green-800 dark:bg-green-900/20 dark:border-green-700 dark:text-green-200' : 'bg-red-50 border border-red-300 text-red-800 dark:bg-red-900/20 dark:border-red-700 dark:text-red-200'}`}>
                <p className="whitespace-pre-line">{importResult.message}</p>
              </div>
            )}
          </div>

          {/* Info */}
          <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-300 dark:border-blue-700 rounded-lg p-4">
            <p className="text-sm text-blue-800 dark:text-blue-300">
              Processing may take a few minutes. The import will continue in the background.
            </p>
          </div>
        </div>
      )}

      {/* Phase 3: Preview */}
      {phase === 'preview' && (
        <div className="space-y-6">
          {/* Loading State */}
          {loadingPreview && (
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
              <div className="flex items-center justify-center text-gray-600 dark:text-gray-400">
                Loading preview...
              </div>
            </div>
          )}

          {/* Preview Content */}
          {!loadingPreview && previewData && jobStatus && (
            <>
              {/* Summary Stats */}
              <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">Import Preview</h2>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="bg-blue-50 dark:bg-blue-900/20 rounded-lg p-3">
                    <div className="text-xs text-gray-600 dark:text-gray-400">Total Uploaded</div>
                    <div className="text-2xl font-bold text-blue-600 dark:text-blue-400">{jobStatus.total_items}</div>
                  </div>
                  <div className="bg-green-50 dark:bg-green-900/20 rounded-lg p-3">
                    <div className="text-xs text-gray-600 dark:text-gray-400">New Items</div>
                    <div className="text-2xl font-bold text-green-600 dark:text-green-400">
                      {previewData.items?.filter((item: any) => !item.is_duplicate).length || 0}
                    </div>
                  </div>
                  <div className="bg-yellow-50 dark:bg-yellow-900/20 rounded-lg p-3">
                    <div className="text-xs text-gray-600 dark:text-gray-400">Duplicates</div>
                    <div className="text-2xl font-bold text-yellow-600 dark:text-yellow-400">
                      {previewData.items?.filter((item: any) => item.is_duplicate).length || 0}
                    </div>
                  </div>
                  <div className="bg-purple-50 dark:bg-purple-900/20 rounded-lg p-3">
                    <div className="text-xs text-gray-600 dark:text-gray-400">Selected for Import</div>
                    <div className="text-2xl font-bold text-purple-600 dark:text-purple-400">
                      {selectedIndices.length}
                    </div>
                  </div>
                </div>
              </div>

              {/* Parent Category Approval Section */}
              {previewData.suggested_new_parents && previewData.suggested_new_parents.length > 0 && (
                <div className="bg-blue-50 dark:bg-blue-900/20 border-2 border-blue-300 dark:border-blue-700 rounded-lg p-4">
                  <div className="mb-3">
                    <h4 className="text-base font-semibold text-blue-900 dark:text-blue-100">
                      New Parent Categories Suggested by AI
                    </h4>
                    <p className="text-sm text-blue-700 dark:text-blue-300 mt-1">
                      The AI suggested {previewData.suggested_new_parents.length} new parent {previewData.suggested_new_parents.length === 1 ? 'category' : 'categories'} that {previewData.suggested_new_parents.length === 1 ? 'doesn\'t' : 'don\'t'} exist yet.
                      Please review and approve the ones you want to create.
                    </p>
                  </div>

                  <div className="space-y-3">
                    {previewData.suggested_new_parents.map((parent: any) => (
                      <div
                        key={parent.name}
                        className={`p-3 rounded-lg border-2 transition-colors ${
                          approvedParents.has(parent.name)
                            ? 'bg-green-50 dark:bg-green-900/20 border-green-400 dark:border-green-600'
                            : 'bg-white dark:bg-gray-800 border-gray-300 dark:border-gray-600'
                        }`}
                      >
                        <div className="flex items-start">
                          <input
                            type="checkbox"
                            id={`parent-${parent.name}`}
                            checked={approvedParents.has(parent.name)}
                            onChange={(e) => {
                              const newApproved = new Set(approvedParents);
                              if (e.target.checked) {
                                newApproved.add(parent.name);
                              } else {
                                newApproved.delete(parent.name);
                              }
                              setApprovedParents(newApproved);
                            }}
                            className="mt-1 h-4 w-4 text-green-600 dark:text-green-400 focus:ring-green-500 border-gray-300 dark:border-gray-600 rounded"
                          />
                          <label htmlFor={`parent-${parent.name}`} className="ml-3 flex-1">
                            <div className="flex items-center justify-between gap-2">
                              <input
                                type="text"
                                value={editedParentNames[parent.name] ?? parent.name}
                                onChange={(e) => {
                                  setEditedParentNames({
                                    ...editedParentNames,
                                    [parent.name]: e.target.value
                                  });
                                }}
                                onClick={(e) => e.stopPropagation()}
                                className="flex-1 px-2 py-1 text-sm font-medium text-gray-900 dark:text-white bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded focus:outline-none focus:ring-2 focus:ring-blue-500"
                                placeholder="Category name"
                              />
                              <div className="text-sm text-gray-600 dark:text-gray-400 whitespace-nowrap">
                                {parent.items_count} item{parent.items_count !== 1 ? 's' : ''}
                              </div>
                            </div>
                            <div className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                              {parent.description}
                            </div>
                            {approvedParents.has(parent.name) && (
                              <div className="text-sm text-green-600 dark:text-green-400 mt-1 font-medium">
                                ✓ Approved - will be created during import
                              </div>
                            )}
                          </label>
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="mt-3 flex justify-between items-center">
                    <button
                      onClick={() => {
                        const allNames = new Set<string>(previewData.suggested_new_parents?.map((p: any) => p.name) || []);
                        setApprovedParents(allNames);
                      }}
                      className="text-sm text-blue-600 dark:text-blue-400 hover:underline"
                    >
                      Approve All
                    </button>
                    <button
                      onClick={() => setApprovedParents(new Set())}
                      className="text-sm text-gray-600 dark:text-gray-400 hover:underline"
                    >
                      Clear All
                    </button>
                  </div>
                </div>
              )}

              {/* Action Buttons */}
              <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-4">
              <div className="flex items-center justify-between">
                <div className="flex gap-2">
                    <button
                      onClick={() => setSelectedIndices(previewData.items.map((_: any, idx: number) => idx))}
                      className="px-3 py-2 text-sm bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
                    >
                      Select All
                    </button>
                    <button
                      onClick={() => setSelectedIndices([])}
                      className="px-3 py-2 text-sm bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
                    >
                      Deselect All
                    </button>
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={resetToUpload}
                      className="px-4 py-2 text-sm bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
                    >
                      Back to Upload
                    </button>
                    <button
                      onClick={() => handleExecuteImport()}
                      disabled={selectedIndices.length === 0 || executing || importResult?.type === 'success'}
                      className="px-4 py-2 text-sm bg-green-600 hover:bg-green-700 disabled:bg-gray-400 disabled:cursor-not-allowed text-white rounded font-medium transition-colors"
                    >
                      {executing ? 'Importing...' : `Confirm Import (${selectedIndices.length} items)`}
                    </button>
                </div>
              </div>

              {importResult && (
                <div
                  className={`mt-3 px-4 py-3 rounded ${
                    importResult.type === 'success'
                      ? 'bg-green-50 text-green-800 border border-green-200'
                      : 'bg-red-50 text-red-800 border border-red-200'
                  }`}
                >
                  <pre className="whitespace-pre-wrap text-sm font-medium">{importResult.message}</pre>
                </div>
              )}
            </div>

              {/* Items Table */}
              <div className="bg-white dark:bg-gray-800 rounded-lg shadow overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
                    <thead className="bg-gray-50 dark:bg-gray-700">
                      <tr>
                        <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">Select</th>
                        <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">Image</th>
                        <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">Title</th>
                        <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">Category</th>
                        <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">Tags</th>
                        <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">Inventory</th>
                        <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">Qty</th>
                        <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">Price</th>
                        <th className="px-2 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">ASIN</th>
                      </tr>
                    </thead>
                    <tbody className="bg-white dark:bg-gray-800 divide-y divide-gray-200 dark:divide-gray-700">
                      {previewData.items?.map((item: any, idx: number) => (
                        <tr
                          key={idx}
                          className={`${selectedIndices.includes(idx) ? 'bg-blue-50 dark:bg-blue-900/20' : ''} ${item.is_duplicate ? 'opacity-60' : ''}`}
                        >
                          <td className="px-2 py-2 whitespace-nowrap">
                            <input
                              type="checkbox"
                              checked={selectedIndices.includes(idx)}
                              onChange={(e) => {
                                if (e.target.checked) {
                                  setSelectedIndices([...selectedIndices, idx]);
                                } else {
                                  setSelectedIndices(selectedIndices.filter(i => i !== idx));
                                }
                              }}
                              className="w-4 h-4 text-blue-600 bg-gray-100 border-gray-300 rounded focus:ring-blue-500"
                            />
                          </td>
                          <td className="px-2 py-2 whitespace-nowrap">
                            <img
                              src={item.image_url || getPlaceholderImage(item.ai_category || item.amazon_category || 'Amazon')}
                              alt={item.description}
                              className="w-10 h-10 object-cover rounded"
                              onError={(e) => {
                                e.currentTarget.src = getPlaceholderImage(item.ai_category || 'Amazon');
                              }}
                            />
                          </td>
                          <td className="px-2 py-2">
                            <div className="flex items-center gap-2">
                              <div
                                className="text-xs font-medium text-gray-900 dark:text-white max-w-xs truncate"
                                title={item.description}
                              >
                                {item.description}
                              </div>
                              {item.is_duplicate && (
                                <span className="px-1.5 py-0.5 text-xs bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300 rounded whitespace-nowrap">
                                  Duplicate
                                </span>
                              )}
                            </div>
                            {item.order_id && (
                              <div className="text-xs text-gray-500 dark:text-gray-400 truncate">Order: {item.order_id}</div>
                            )}
                          </td>
                          <td className="px-2 py-2">
                            <select
                              value={itemCategories[idx] !== undefined ? (itemCategories[idx] || '') : ''}
                              onChange={(e) =>
                                setItemCategories({
                                  ...itemCategories,
                                  [idx]: e.target.value ? parseInt(e.target.value) : null
                                })
                              }
                            className="text-xs px-1.5 py-1 w-40 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded text-gray-900 dark:text-white"
                          >
                            <option value="">
                              AI: {item.ai_category || 'Uncategorized'}{item.ai_subcategory ? ` > ${item.ai_subcategory}` : ''}
                            </option>
                            {sortedCategories.map(cat => (
                              <option key={cat.id} value={cat.id}>{cat.name}</option>
                            ))}
                          </select>
                          </td>
                          <td className="px-2 py-2">
                            <div className="flex flex-wrap gap-1 max-w-xs">
                              {Array.isArray(item.ai_tags) && item.ai_tags.length > 0 ? (
                                item.ai_tags.map((tag: string, tagIdx: number) => (
                                  <span
                                    key={tagIdx}
                                    className="px-1.5 py-0.5 text-xs bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded"
                                  >
                                    {tag}
                                  </span>
                                ))
                              ) : (
                                <span className="text-xs text-gray-400">No tags</span>
                              )}
                            </div>
                          </td>
                          <td className="px-2 py-2 whitespace-nowrap">
                            <select
                              value={itemInventories[idx] || selectedInventoryId}
                              onChange={(e) =>
                                setItemInventories({ ...itemInventories, [idx]: parseInt(e.target.value) })
                              }
                              className="text-xs px-1.5 py-1 w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded text-gray-900 dark:text-white"
                            >
                              {inventories.map((inv) => (
                                <option key={inv.id} value={inv.id}>
                                  {inv.name}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="px-2 py-2 whitespace-nowrap text-xs text-gray-900 dark:text-white text-center">
                            {item.quantity}
                          </td>
                          <td className="px-2 py-2 whitespace-nowrap text-xs text-gray-900 dark:text-white">
                            ${item.price?.toFixed(2)}
                          </td>
                          <td className="px-2 py-2 whitespace-nowrap text-xs text-gray-900 dark:text-white">
                            {item.asin}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* Duplicate resolution modal */}
      {showDuplicateModal && previewData?.items && (
        <DuplicateReviewModal
          duplicates={selectedIndices
            .map(index => ({ item: previewData.items[index], index }))
            .filter(({ item }) => item.is_duplicate)
            .map(({ item, index }) => ({
              item: {
                title: item.description || item.title || 'Untitled',
                sku: item.sku || item.asin,
                quantity: item.quantity || 1,
                price_per_unit: item.price || 0,
                category: item.ai_category || 'Uncategorized',
                subcategory: item.ai_subcategory || '',
                tags: item.ai_tags || [],
                duplicate: item.duplicate
                  ? {
                      existing_item_id: item.duplicate.id,
                      existing_sku: item.duplicate.sku,
                      existing_title: item.duplicate.title,
                      match_confidence: 'high',
                      match_reason: 'ASIN match'
                    }
                  : undefined,
                will_import: true,
              },
              index
            }))}
          onResolve={(resolutions) => {
            setConflictResolutions(resolutions as any);
            setShowDuplicateModal(false);
            handleExecuteImport(resolutions as any);
          }}
          onCancel={() => setShowDuplicateModal(false)}
        />
      )}
    </div>
  );
}
