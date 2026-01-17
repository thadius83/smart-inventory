import React, { useState, useEffect, useMemo } from 'react';
import { importApi, inventoriesApi, categoriesApi } from '../services/api';
import { ImportPreview, ImportPreviewItem, Inventory, Category } from '../types';
import DuplicateReviewModal from '../components/DuplicateReviewModal';
import ErrorPanel from '../components/ErrorPanel';
import ProgressIndicator from '../components/ProgressIndicator';
import { getPlaceholderImage } from '../utils/placeholderImages';

const UniversalInput: React.FC = () => {
  const [text, setText] = useState('');
  const [source, setSource] = useState('email');
  const [inputMode, setInputMode] = useState<'text' | 'pdf' | 'manual'>('text');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState<string>('');
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [selectedItems, setSelectedItems] = useState<Set<number>>(new Set());
  const [importing, setImporting] = useState(false);
  const [importSuccess, setImportSuccess] = useState(false);
  const [showDuplicateModal, setShowDuplicateModal] = useState(false);
  const [conflictResolutions, setConflictResolutions] = useState<{ [key: number]: 'skip' | 'update' | 'create_new' }>({});
  const [error, setError] = useState<{ type?: string; message: string; suggestion?: string; technicalDetails?: string } | null>(null);
  const [parseStartTime, setParseStartTime] = useState<number>(0);
  const [inventories, setInventories] = useState<Inventory[]>([]);
  const [selectedInventoryId, setSelectedInventoryId] = useState<number | undefined>(undefined);
  const [showDiagnostics, setShowDiagnostics] = useState(false);
  const [itemInventories, setItemInventories] = useState<Record<number, number>>({});
  const [categories, setCategories] = useState<Category[]>([]);
  const [itemCategories, setItemCategories] = useState<Record<number, number | null>>({});
  const [importResult, setImportResult] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [approvedParents, setApprovedParents] = useState<Set<string>>(new Set());
  const [editedParentNames, setEditedParentNames] = useState<Record<string, string>>({});

  // Manual entry form state
  const [manualTitle, setManualTitle] = useState('');
  const [manualSku, setManualSku] = useState('');
  const [manualQuantity, setManualQuantity] = useState(1);
  const [manualCostPerUnit, setManualCostPerUnit] = useState(0);
  const [manualCategory, setManualCategory] = useState('');
  const [manualImageUrl, setManualImageUrl] = useState('');
  const [imageInputMode, setImageInputMode] = useState<'upload' | 'url'>('url');
  const [manualTags, setManualTags] = useState('');
  const [manualStorageContainer, setManualStorageContainer] = useState('');
  const [manualProductUrl, setManualProductUrl] = useState('');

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

  const parentCategories = useMemo(() => sortedCategories.filter((cat) => !cat.parent_id), [sortedCategories]);
  const childrenByParent = useMemo(() => {
    const map: Record<number, Category[]> = {};
    categories.forEach((cat) => {
      if (cat.parent_id) {
        if (!map[cat.parent_id]) map[cat.parent_id] = [];
        map[cat.parent_id].push(cat);
      }
    });
    Object.values(map).forEach((list) => list.sort((a, b) => a.name.localeCompare(b.name)));
    return map;
  }, [categories]);

  const parentById = useMemo(() => {
    const map: Record<number, Category> = {};
    categories.forEach((c) => {
      map[c.id] = c;
    });
    return map;
  }, [categories]);

  // Map AI suggestion to category id (prefers matching child with parent name; leaves unset if child not found)
  const findCategoryIdForItem = (item: ImportPreviewItem): number | null => {
    let aiParent = item.category || '';
    let aiSub = item.subcategory || '';

    if (!aiSub && aiParent.includes('>')) {
      const parts = aiParent.split('>').map((s) => s.trim());
      aiParent = parts[0] || aiParent;
      aiSub = parts[1] || '';
    }

    const parentName = aiParent.toLowerCase();
    const subName = aiSub.toLowerCase();

    const parent = parentCategories.find((p) => p.name.toLowerCase() === parentName) || null;
    if (parent) {
      const child = (childrenByParent[parent.id] || []).find((c) => c.name.toLowerCase() === subName);
      if (child) return child.id;
      return null; // keep AI suggestion visible if child not found
    }
    // No exact parent match; try exact child match by name
    const childOnly = categories.find((c) => c.parent_id && c.name.toLowerCase() === subName);
    if (childOnly) return childOnly.id;
    return null; // leave unset to show AI suggestion
  };

  // Initialize per-item category selections from AI suggestions
  useEffect(() => {
    if (!preview || categories.length === 0) return;
    const next: Record<number, number | null> = {};
    preview.items.forEach((item, idx) => {
      next[idx] = findCategoryIdForItem(item);
    });
    setItemCategories(next);
  }, [preview, categories, parentCategories, childrenByParent]);
  const [manualDescription, setManualDescription] = useState('');
  const [manualSupplier, setManualSupplier] = useState('');
  const [manualOrderNumber, setManualOrderNumber] = useState('');
  const [manualOrderDate, setManualOrderDate] = useState(new Date().toISOString().split('T')[0]);
  const [manualPdfFile, setManualPdfFile] = useState<File | null>(null);

  useEffect(() => {
    loadInventories();
    loadCategories();
  }, []);

  const loadInventories = async () => {
    try {
      const data = await inventoriesApi.getAll();
      setInventories(data);
      // Set default inventory if exists
      const defaultInv = data.find(inv => inv.is_default);
      if (defaultInv) setSelectedInventoryId(defaultInv.id);
    } catch (error) {
      console.error('Failed to load inventories:', error);
    }
  };

  // Clear import banner when switching input modes
  useEffect(() => {
    setImportResult(null);
    setImportSuccess(false);
  }, [inputMode]);

  const loadCategories = async () => {
    try {
      const data = await categoriesApi.getAll();
      setCategories(data);
    } catch (error) {
      console.error('Failed to load categories:', error);
    }
  };

  const handleParse = async () => {
    if (inputMode === 'text' && !text.trim()) {
      setError({ message: 'Please paste some text to parse' });
      return;
    }

    if (inputMode === 'pdf' && !selectedFile) {
      setError({ message: 'Please select a PDF file' });
      return;
    }

    setLoading(true);
    setImportSuccess(false);
    setError(null);
    setParseStartTime(Date.now());

    try {
      let result;

      if (inputMode === 'pdf' && selectedFile) {
        setLoadingStep('📄 Extracting text from PDF...');
        const formData = new FormData();
        formData.append('file', selectedFile);
        setLoadingStep('🤖 Sending to AI for parsing...');
        result = await importApi.parsePdf(formData);
        setLoadingStep('✨ Processing results...');
      } else {
        setLoadingStep('🤖 Analyzing text with AI...');
        result = await importApi.parse({ text, source });
      }

      // Check for errors in response
      if (!result.success && result.error) {
        setError({
          type: result.error_type,
          message: result.error,
          technicalDetails: result.diagnostics ? JSON.stringify(result.diagnostics, null, 2) : undefined
        });
        return;
      }

      setPreview(result);

      // Debug: Log suggested parents
      console.log('Preview suggested_new_parents:', result.suggested_new_parents);

      // Auto-approve all suggested parent categories by default
      if (result.suggested_new_parents && result.suggested_new_parents.length > 0) {
        const autoApproved = new Set(result.suggested_new_parents.map(p => p.name));
        setApprovedParents(autoApproved);
      }

      // Select all items that will import by default
      const defaultSelected = new Set<number>();
      const inventoryMap: Record<number, number> = {};

      result.items.forEach((item, index) => {
        if (item.will_import) {
          defaultSelected.add(index);
        }
        // Initialize inventory for all items to the selected default
        if (selectedInventoryId) {
          inventoryMap[index] = selectedInventoryId;
        }
      });

      setSelectedItems(defaultSelected);
      setItemInventories(inventoryMap);
    } catch (error: any) {
      const errorData = error.response?.data;
      setError({
        type: errorData?.error_type || 'generic_error',
        message: errorData?.detail || error.message,
        technicalDetails: errorData?.diagnostics ? JSON.stringify(errorData.diagnostics, null, 2) : undefined
      });
    } finally {
      setLoading(false);
      setLoadingStep('');
    }
  };

  const handleManualPreview = () => {
    // Validate required fields
    if (!manualTitle.trim()) {
      setError({ message: 'Title is required' });
      return;
    }
    if (!manualCategory.trim()) {
      setError({ message: 'Category is required' });
      return;
    }
    if (manualQuantity <= 0) {
      setError({ message: 'Quantity must be greater than 0' });
      return;
    }
    if (manualCostPerUnit < 0) {
      setError({ message: 'Cost cannot be negative' });
      return;
    }

    // Use placeholder if no image provided
    const imageUrl = manualImageUrl.trim() || getPlaceholderImage(manualCategory);

    // Create preview with single manual item
    const manualItem: ImportPreviewItem = {
      title: manualTitle,
      sku: manualSku || undefined,
      quantity: manualQuantity,
      price_per_unit: manualCostPerUnit,
      category: manualCategory,
      subcategory: 'Miscellaneous',
      attributes: '',
      tags: manualTags.split(',').map(t => t.trim()).filter(Boolean),
      image_url: imageUrl,
      product_url: manualProductUrl || undefined,
      will_import: true,
      order_id: manualOrderNumber || `MANUAL-${Date.now()}`,
      supplier: manualSupplier || 'Manual Entry',
      order_date: manualOrderDate
    };

    const preview: ImportPreview = {
      success: true,
      items: [manualItem],
      order_info: {
        order_number: manualOrderNumber || `MANUAL-${Date.now()}`,
        supplier: manualSupplier || 'Manual Entry',
        order_date: manualOrderDate,
        currency: 'AUD',
        total_cost: manualCostPerUnit * manualQuantity
      },
      duplicate_count: 0,
      new_items_count: 1,
      total_items: 1
    };

    setPreview(preview);
    setSelectedItems(new Set([0])); // Auto-select the single item
    if (selectedInventoryId) {
      setItemInventories({ 0: selectedInventoryId });
    }
    setError(null);
  };

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file && file.type === 'application/pdf') {
      setSelectedFile(file);
    } else {
      alert('Please select a PDF file');
      event.target.value = '';
    }
  };

  const handleToggleItem = (index: number) => {
    const newSelected = new Set(selectedItems);
    if (newSelected.has(index)) {
      newSelected.delete(index);
    } else {
      newSelected.add(index);
    }
    setSelectedItems(newSelected);
  };

  const handleImport = async () => {
    if (!preview) return;
    setImportResult(null);

    // Check for duplicates among selected items
    const selectedIndices = Array.from(selectedItems);
    const duplicates = selectedIndices
      .map(index => ({ item: preview.items[index], index }))
      .filter(({ item }) => item.duplicate);

    // If there are duplicates and no resolutions yet, show modal
    if (duplicates.length > 0 && Object.keys(conflictResolutions).length === 0) {
      setShowDuplicateModal(true);
      return;
    }

    setImporting(true);

    try {
      // Build approved parents list from preview with edited names
      const approvedParentsList = preview.suggested_new_parents
        ?.filter(p => approvedParents.has(p.name))
        .map(p => ({
          name: editedParentNames[p.name] || p.name,
          description: p.description
        })) || [];

      const result = await importApi.execute({
        order_info: preview.order_info,
        items: preview.items,
        selected_indices: selectedIndices.length > 0 ? selectedIndices : null,
        conflict_resolutions: conflictResolutions,
        inventory_id: selectedInventoryId,
        item_inventories: itemInventories,
        approved_parents: approvedParentsList.length > 0 ? approvedParentsList : undefined,
      });

      setImportSuccess(true);
      // Inline success feedback instead of alert
      setImportResult({
        type: 'success',
        message: `Successfully imported ${result.imported_count} items.`
      });

      // Clear form
      setText('');
      setPreview(null);
      setSelectedItems(new Set());
      setConflictResolutions({});
      setApprovedParents(new Set());
      setEditedParentNames({});
    } catch (error: any) {
      setImportResult({
        type: 'error',
        message: error.response?.data?.detail || error.message || 'Import failed'
      });
    } finally {
      setImporting(false);
    }
  };

  const handleDuplicateResolve = (resolutions: { [key: number]: 'skip' | 'update' | 'create_new' }) => {
    setConflictResolutions(resolutions);
    setShowDuplicateModal(false);
    // Auto-trigger import after resolving
    setTimeout(() => {
      if (preview) {
        handleImportAfterResolution(resolutions);
      }
    }, 100);
  };

  const handleImportAfterResolution = async (resolutions: { [key: number]: 'skip' | 'update' | 'create_new' }) => {
    if (!preview) return;

    setImportResult(null);
    setImporting(true);

    try {
      const selectedIndices = Array.from(selectedItems);

      // Build approved parents list from preview with edited names
      const approvedParentsList = preview.suggested_new_parents
        ?.filter(p => approvedParents.has(p.name))
        .map(p => ({
          name: editedParentNames[p.name] || p.name,
          description: p.description
        })) || [];

      const result = await importApi.execute({
        order_info: preview.order_info,
        items: preview.items,
        selected_indices: selectedIndices.length > 0 ? selectedIndices : null,
        conflict_resolutions: resolutions,
        inventory_id: selectedInventoryId,
        item_inventories: itemInventories,
        approved_parents: approvedParentsList.length > 0 ? approvedParentsList : undefined,
      });

      setImportSuccess(true);
      setImportResult({
        type: 'success',
        message: `Successfully imported ${result.imported_count} items.`
      });

      // Clear form
      setText('');
      setPreview(null);
      setSelectedItems(new Set());
      setConflictResolutions({});
      setApprovedParents(new Set());
      setEditedParentNames({});
    } catch (error: any) {
      setImportResult({
        type: 'error',
        message: error.response?.data?.detail || error.message || 'Import failed'
      });
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="px-4 py-6">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-gray-900 dark:text-white">Universal Input</h2>
        <p className="mt-1 text-sm text-gray-600 dark:text-gray-400">
          Paste order confirmation emails, invoices, or receipts. AI will extract and categorize items automatically.
        </p>
      </div>

      {importResult && (
        <div
          className={`mb-4 px-4 py-3 rounded ${
            importResult.type === 'success'
              ? 'bg-green-50 text-green-800 border border-green-200'
              : 'bg-red-50 text-red-800 border border-red-200'
          }`}
        >
          <pre className="whitespace-pre-wrap text-sm font-medium">{importResult.message}</pre>
        </div>
      )}

      {/* Input Section */}
      <div className="bg-white dark:bg-gray-800 shadow rounded-lg p-6 mb-6">
        {/* Input Mode Toggle */}
        <div className="mb-4 flex gap-2">
          <button
            onClick={() => setInputMode('text')}
            className={`px-4 py-2 rounded font-medium ${
              inputMode === 'text'
                ? 'bg-indigo-600 text-white'
                : 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300'
            }`}
          >
            Paste Text
          </button>
          <button
            onClick={() => setInputMode('pdf')}
            className={`px-4 py-2 rounded font-medium ${
              inputMode === 'pdf'
                ? 'bg-indigo-600 text-white'
                : 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300'
            }`}
          >
            Upload PDF
          </button>
          <button
            onClick={() => setInputMode('manual')}
            className={`px-4 py-2 rounded font-medium ${
              inputMode === 'manual'
                ? 'bg-indigo-600 text-white'
                : 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300'
            }`}
          >
            Manual Entry
          </button>
        </div>

        {/* Inventory selector - visible for both text and PDF modes */}
        <div className="mb-4">
          <label htmlFor="inventory" className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            Default Inventory (can be changed per-item in preview)
          </label>
          <select
            id="inventory"
            value={selectedInventoryId || ''}
            onChange={(e) => setSelectedInventoryId(e.target.value ? Number(e.target.value) : undefined)}
            className="mt-1 block w-full pl-3 pr-10 py-2 text-base border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm rounded-md"
          >
            <option value="">No Inventory</option>
            {inventories.map(inv => (
              <option key={inv.id} value={inv.id}>{inv.name}</option>
            ))}
          </select>
        </div>

        {inputMode === 'text' && (
          <>
            <div className="mb-4">
              <label htmlFor="source" className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Source Type
              </label>
              <select
                id="source"
                value={source}
                onChange={(e) => setSource(e.target.value)}
                className="mt-1 block w-full pl-3 pr-10 py-2 text-base border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm rounded-md"
              >
                <option value="email">Email</option>
                <option value="manual">Manual Entry</option>
                <option value="mouser">Mouser</option>
                <option value="digikey">DigiKey</option>
                <option value="amazon">Amazon</option>
                <option value="aliexpress">AliExpress</option>
              </select>
            </div>

            <div className="mb-4">
              <label htmlFor="text" className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Paste Order Text
              </label>
              <textarea
                id="text"
                rows={12}
                value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste your order confirmation, invoice, or receipt text here..."
            className="shadow-sm focus:ring-indigo-500 focus:border-indigo-500 block w-full sm:text-sm border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-400 dark:placeholder-gray-500 rounded-md"
          />
            </div>
          </>
        )}

        {inputMode === 'pdf' && (
          <div className="mb-4">
            <label htmlFor="pdf-file" className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Select PDF File
            </label>
            <input
              id="pdf-file"
              type="file"
              accept="application/pdf"
              onChange={handleFileChange}
              className="block w-full text-sm text-gray-900 dark:text-gray-300 border border-gray-300 dark:border-gray-600 rounded-lg cursor-pointer bg-white dark:bg-gray-700 focus:outline-none"
            />
            {selectedFile && (
              <p className="mt-2 text-sm text-gray-600 dark:text-gray-400">
                Selected: {selectedFile.name}
              </p>
            )}
          </div>
        )}

        {inputMode === 'manual' && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="col-span-2">
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Title <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  value={manualTitle}
                  onChange={(e) => setManualTitle(e.target.value)}
                  placeholder="e.g., Arduino Uno R3"
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  SKU (optional)
                </label>
                <input
                  type="text"
                  value={manualSku}
                  onChange={(e) => setManualSku(e.target.value)}
                  placeholder="Auto-generated if blank"
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Quantity <span className="text-red-500">*</span>
                </label>
                <input
                  type="number"
                  min="1"
                  value={manualQuantity}
                  onChange={(e) => setManualQuantity(parseInt(e.target.value) || 1)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Cost per Unit <span className="text-red-500">*</span>
                </label>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={manualCostPerUnit}
                  onChange={(e) => setManualCostPerUnit(parseFloat(e.target.value) || 0)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Category <span className="text-red-500">*</span>
                </label>
                <select
                  value={manualCategory}
                  onChange={(e) => setManualCategory(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                >
                  <option value="">Select a category...</option>
                  {sortedCategories.map(cat => (
                    <option key={cat.id} value={cat.name}>
                      {cat.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-span-2">
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Image (optional - placeholder will be used if empty)
                </label>
                <div className="flex gap-4 mb-2">
                  <label className="inline-flex items-center">
                    <input
                      type="radio"
                      checked={imageInputMode === 'url'}
                      onChange={() => setImageInputMode('url')}
                      className="mr-2"
                    />
                    Image URL
                  </label>
                  <label className="inline-flex items-center">
                    <input
                      type="radio"
                      checked={imageInputMode === 'upload'}
                      onChange={() => setImageInputMode('upload')}
                      className="mr-2"
                    />
                    Upload File
                  </label>
                </div>
                {imageInputMode === 'url' ? (
                  <input
                    type="url"
                    value={manualImageUrl}
                    onChange={(e) => setManualImageUrl(e.target.value)}
                    placeholder="https://example.com/image.jpg"
                    className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                  />
                ) : (
                  <input
                    type="file"
                    accept="image/*"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      if (file) {
                        // For now, just use a placeholder - proper upload would require API call
                        setManualImageUrl(URL.createObjectURL(file));
                      }
                    }}
                    className="block w-full text-sm text-gray-900 dark:text-gray-300 border border-gray-300 dark:border-gray-600 rounded-lg cursor-pointer bg-white dark:bg-gray-700"
                  />
                )}
              </div>

              <div className="col-span-2">
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Tags (comma-separated)
                </label>
                <input
                  type="text"
                  value={manualTags}
                  onChange={(e) => setManualTags(e.target.value)}
                  placeholder="e.g., microcontroller, arduino, atmega328"
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Storage Container
                </label>
                <input
                  type="text"
                  value={manualStorageContainer}
                  onChange={(e) => setManualStorageContainer(e.target.value)}
                  placeholder="e.g., Box A-3"
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Product URL
                </label>
                <input
                  type="url"
                  value={manualProductUrl}
                  onChange={(e) => setManualProductUrl(e.target.value)}
                  placeholder="https://..."
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div className="col-span-2">
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Description / Notes
                </label>
                <textarea
                  rows={3}
                  value={manualDescription}
                  onChange={(e) => setManualDescription(e.target.value)}
                  placeholder="Additional details about this item..."
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Supplier / Source
                </label>
                <input
                  type="text"
                  value={manualSupplier}
                  onChange={(e) => setManualSupplier(e.target.value)}
                  placeholder="e.g., Amazon, DigiKey, AliExpress"
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Order Number
                </label>
                <input
                  type="text"
                  value={manualOrderNumber}
                  onChange={(e) => setManualOrderNumber(e.target.value)}
                  placeholder="e.g., 123-4567890-1234567"
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Order Date
                </label>
                <input
                  type="date"
                  value={manualOrderDate}
                  onChange={(e) => setManualOrderDate(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Reference PDF (optional)
                </label>
                <input
                  type="file"
                  accept="application/pdf"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) {
                      setManualPdfFile(file);
                    }
                  }}
                  className="block w-full text-sm text-gray-900 dark:text-gray-300 border border-gray-300 dark:border-gray-600 rounded-lg cursor-pointer bg-white dark:bg-gray-700"
                />
                {manualPdfFile && (
                  <p className="mt-1 text-sm text-gray-600 dark:text-gray-400">
                    Selected: {manualPdfFile.name}
                  </p>
                )}
              </div>
            </div>
          </div>
        )}

        <button
          onClick={inputMode === 'manual' ? handleManualPreview : handleParse}
          disabled={loading || (inputMode === 'text' ? !text.trim() : inputMode === 'pdf' ? !selectedFile : !manualTitle || !manualCategory)}
          className="w-full inline-flex justify-center items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-indigo-600 dark:bg-indigo-700 hover:bg-indigo-700 dark:hover:bg-indigo-600 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:bg-gray-400 dark:disabled:bg-gray-600 disabled:cursor-not-allowed"
        >
          {loading ? (
            <>
              <svg className="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              {loadingStep || 'Parsing with AI...'}
            </>
          ) : inputMode === 'manual' ? (
            'Generate Preview'
          ) : (
            'Parse & Preview'
          )}
        </button>
      </div>

      {/* Error Panel */}
      {error && <ErrorPanel error={error} onClose={() => setError(null)} />}

      {/* Progress Indicator */}
      {loading && preview && preview.diagnostics && (
        <ProgressIndicator
          step={loadingStep || 'Processing...'}
          details={{
            tokensUsed: preview.diagnostics.tokens_used,
            tokensLimit: preview.diagnostics.tokens_limit,
            itemsFound: preview.items?.length,
            duration: preview.diagnostics.duration
          }}
        />
      )}

      {/* Preview Section */}
      {preview && (
        <div className="bg-white dark:bg-gray-800 shadow rounded-lg p-6">
          <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-4">Import Preview</h3>

          {/* Summary */}
          <div className="mb-6 flex justify-between items-center">
            <div className="text-sm text-gray-600 dark:text-gray-400">
              <span className="font-medium">{preview.total_items}</span> items found
              {preview.duplicate_count > 0 && (
                <span className="ml-2 text-yellow-600 dark:text-yellow-400">
                  ({preview.duplicate_count} duplicates detected)
                </span>
              )}
            </div>
            <div className="flex items-center gap-4">
              <button
                onClick={() => setShowDiagnostics(!showDiagnostics)}
                className="text-sm text-indigo-600 dark:text-indigo-400 hover:underline"
              >
                {showDiagnostics ? 'Hide' : 'Show'} Diagnostics
              </button>
              <div className="text-sm text-gray-600 dark:text-gray-400">
                <span className="font-medium">{selectedItems.size}</span> selected for import
              </div>
            </div>
          </div>

          {/* Diagnostics Panel */}
          {showDiagnostics && (
            <div className="mb-6 p-4 bg-gray-900 dark:bg-gray-950 rounded-lg border border-gray-700 text-sm font-mono overflow-x-auto">
              <div className="flex justify-between items-center mb-3">
                <h4 className="text-base font-semibold text-green-400">AI Extraction Diagnostics</h4>
                <button
                  onClick={() => navigator.clipboard.writeText(JSON.stringify({
                    diagnostics: preview.diagnostics,
                    order_info: preview.order_info,
                    items: preview.items
                  }, null, 2))}
                  className="text-xs px-2 py-1 bg-gray-700 hover:bg-gray-600 text-gray-300 rounded"
                >
                  Copy JSON
                </button>
              </div>

              {/* AI Model Info */}
              {preview.diagnostics && (
                <div className="mb-4 pb-4 border-b border-gray-700">
                  <div className="text-yellow-400 mb-2">Model & Performance:</div>
                  <div className="text-gray-300 space-y-1">
                    <div>Model: <span className="text-blue-400">{preview.diagnostics.model}</span></div>
                    <div>Tokens: <span className="text-blue-400">{preview.diagnostics.tokens_used}/{preview.diagnostics.tokens_limit}</span></div>
                    <div>Duration: <span className="text-blue-400">{preview.diagnostics.duration?.toFixed(2)}s</span></div>
                    <div>Finish Reason: <span className="text-blue-400">{preview.diagnostics.finish_reason}</span></div>
                  </div>
                </div>
              )}

              {/* Order Info */}
              <div className="mb-4 pb-4 border-b border-gray-700">
                <div className="text-yellow-400 mb-2">Top-Level Order Info:</div>
                <pre className="text-gray-300 whitespace-pre-wrap">
                  {JSON.stringify(preview.order_info, null, 2)}
                </pre>
              </div>

              {/* Items by Order */}
              <div>
                <div className="text-yellow-400 mb-2">Extracted Items (Grouped by Order):</div>
                {(() => {
                  const orderGroups = new Map<string, ImportPreviewItem[]>();
                  preview.items.forEach(item => {
                    const orderId = item.order_id || 'no-order-id';
                    if (!orderGroups.has(orderId)) {
                      orderGroups.set(orderId, []);
                    }
                    orderGroups.get(orderId)!.push(item);
                  });

                  return Array.from(orderGroups.entries()).map(([orderId, items]) => (
                    <div key={orderId} className="mb-4">
                      <div className="text-green-400 mb-1">
                        Order: <span className="text-blue-400">{orderId}</span>
                        {items[0]?.supplier && <span className="text-gray-400"> (Store: {items[0].supplier})</span>}
                      </div>
                      <pre className="text-gray-300 whitespace-pre-wrap text-xs ml-4">
                        {JSON.stringify(items.map(item => ({
                          title: item.title,
                          sku: item.sku,
                          quantity: item.quantity,
                          price: item.price_per_unit,
                          order_id: item.order_id,
                          supplier: item.supplier,
                          product_url: item.product_url,
                          image_url: item.image_url,
                          product_id: item.product_id,
                          category: `${item.category} > ${item.subcategory}`,
                          tags: item.tags
                        })), null, 2)}
                      </pre>
                    </div>
                  ));
                })()}
              </div>
            </div>
          )}

          {/* Parent Category Approval Section */}
          {preview.suggested_new_parents && preview.suggested_new_parents.length > 0 && (
            <div className="mb-6 p-4 bg-blue-50 dark:bg-blue-900/20 border-2 border-blue-300 dark:border-blue-700 rounded-lg">
              <div className="mb-3">
                <h4 className="text-base font-semibold text-blue-900 dark:text-blue-100">
                  New Parent Categories Suggested by AI
                </h4>
                <p className="text-sm text-blue-700 dark:text-blue-300 mt-1">
                  The AI suggested {preview.suggested_new_parents.length} new parent {preview.suggested_new_parents.length === 1 ? 'category' : 'categories'} that {preview.suggested_new_parents.length === 1 ? 'doesn\'t' : 'don\'t'} exist yet.
                  Please review and approve the ones you want to create.
                </p>
              </div>

              <div className="space-y-3">
                {preview.suggested_new_parents.map((parent) => (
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
                    const allNames = new Set(preview.suggested_new_parents?.map(p => p.name) || []);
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

          {/* Orders Grouped by Order ID */}
          <div className="space-y-6 mb-6">
            {(() => {
              // Group items by order_id
              const orderGroups = new Map<string, { items: Array<{ item: ImportPreviewItem; index: number }>, supplier?: string }>();

              preview.items.forEach((item, index) => {
                const orderId = item.order_id || 'default';
                if (!orderGroups.has(orderId)) {
                  orderGroups.set(orderId, { items: [], supplier: item.supplier });
                }
                orderGroups.get(orderId)!.items.push({ item, index });
              });

              return Array.from(orderGroups.entries()).map(([orderId, { items, supplier }]) => {
                const orderTotal = items.reduce((sum, { item }) => sum + (item.price_per_unit * item.quantity), 0);
                const allSelected = items.every(({ index }) => selectedItems.has(index));
                const someSelected = items.some(({ index }) => selectedItems.has(index));

                return (
                  <div key={orderId} className="border-2 border-gray-300 dark:border-gray-600 rounded-lg overflow-hidden">
                    {/* Order Header */}
                    <div className="bg-gray-100 dark:bg-gray-700 p-4 border-b border-gray-300 dark:border-gray-600">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-3">
                          <input
                            type="checkbox"
                            checked={allSelected}
                            ref={(el) => {
                              if (el) el.indeterminate = someSelected && !allSelected;
                            }}
                            onChange={() => {
                              if (allSelected) {
                                // Deselect all items in this order
                                items.forEach(({ index }) => {
                                  selectedItems.delete(index);
                                });
                              } else {
                                // Select all items in this order
                                items.forEach(({ index }) => {
                                  selectedItems.add(index);
                                });
                              }
                              setSelectedItems(new Set(selectedItems));
                            }}
                            className="h-5 w-5 text-indigo-600 dark:text-indigo-400 focus:ring-indigo-500 border-gray-300 dark:border-gray-600 rounded"
                          />
                          <div>
                            <h4 className="text-base font-semibold text-gray-900 dark:text-white">
                              {orderId === 'default' ? 'Order' : `Order ${orderId}`}
                            </h4>
                            {supplier && (
                              <p className="text-sm text-gray-600 dark:text-gray-400">
                                Store: {supplier}
                              </p>
                            )}
                          </div>
                        </div>
                        <div className="text-right">
                          <p className="text-sm font-medium text-gray-900 dark:text-white">
                            {items.length} item{items.length !== 1 ? 's' : ''}
                          </p>
                          <p className="text-sm text-gray-600 dark:text-gray-400">
                            Total: ${orderTotal.toFixed(2)}
                          </p>
                        </div>
                      </div>
                    </div>

                    {/* Order Items */}
                    <div className="divide-y divide-gray-200 dark:divide-gray-700">
                      {items.map(({ item, index }) => (
                        <div
                          key={index}
                          className={`p-4 ${
                            item.duplicate ? 'bg-yellow-50 dark:bg-yellow-900/20' : ''
                          } ${selectedItems.has(index) ? 'bg-indigo-50 dark:bg-indigo-900/20' : ''}`}
                        >
                <div className="flex items-start justify-between">
                  <div className="flex items-start space-x-3">
                    <input
                      type="checkbox"
                      checked={selectedItems.has(index)}
                      onChange={() => handleToggleItem(index)}
                      className="mt-1 h-4 w-4 text-indigo-600 dark:text-indigo-400 focus:ring-indigo-500 border-gray-300 dark:border-gray-600 rounded"
                    />
                    <img
                      src={item.image_url || getPlaceholderImage(`${item.category} > ${item.subcategory}`)}
                      alt={item.title}
                      className="w-16 h-16 object-cover rounded border border-gray-200 dark:border-gray-700"
                      onError={(e) => {
                        e.currentTarget.src = getPlaceholderImage(`${item.category} > ${item.subcategory}`);
                      }}
                    />
                    <div className="flex-1">
                      <h4 className="text-sm font-medium text-gray-900 dark:text-white">
                        {item.product_url ? (
                          <a href={item.product_url} target="_blank" rel="noopener noreferrer" className="hover:underline text-indigo-600 dark:text-indigo-400">
                            {item.title} ↗
                          </a>
                        ) : (
                          item.title
                        )}
                      </h4>
                      <dl className="mt-2 text-sm text-gray-600 dark:text-gray-400 grid grid-cols-2 gap-2">
                        {item.order_id && (
                          <div className="col-span-2">
                            <dt className="inline text-gray-500 dark:text-gray-500">Order ID: </dt>
                            <dd className="inline font-medium">{item.order_id}</dd>
                            {item.supplier && (
                              <span className="ml-2">
                                <dt className="inline text-gray-500 dark:text-gray-500">Store: </dt>
                                <dd className="inline font-medium">{item.supplier}</dd>
                              </span>
                            )}
                          </div>
                        )}
                        <div>
                          <dt className="inline text-gray-500 dark:text-gray-500">SKU: </dt>
                          <dd className="inline">{item.sku || 'Auto-generated'}</dd>
                        </div>
                        <div>
                          <dt className="inline text-gray-500 dark:text-gray-500">Qty: </dt>
                          <dd className="inline">{item.quantity}</dd>
                        </div>
                        <div>
                      <dt className="inline text-gray-500 dark:text-gray-500">Category: </dt>
                          <dd className="inline flex flex-wrap items-center gap-2">
                            {(() => {
                              const aiParent = item.category || '';
                              const aiSub =
                                item.subcategory ||
                                (aiParent.includes('>') ? aiParent.split('>').map((s) => s.trim())[1] || '' : '');
                              const aiLabel = aiSub ? `${aiParent.split('>')[0].trim()} > ${aiSub}` : aiParent;
                              return (
                            <select
                              value={itemCategories[index] ?? ''}
                              onChange={(e) => {
                                const catId = e.target.value ? parseInt(e.target.value) : null;
                                setItemCategories({ ...itemCategories, [index]: catId });
                                setPreview((prev) => {
                                  if (!prev) return prev;
                                  const items = [...prev.items];
                                  const cat = categories.find((c) => c.id === catId);
                                  const parent = cat?.parent_id ? parentById[cat.parent_id] : null;
                                  const newCategory = parent ? parent.name : cat?.name || items[index].category;
                                  const newSubcategory = parent ? cat?.name || items[index].subcategory || 'Miscellaneous' : cat?.name || items[index].subcategory || 'Miscellaneous';
                                  items[index] = { ...items[index], category: newCategory, subcategory: newSubcategory };
                                  return { ...prev, items };
                                });
                              }}
                              className="text-sm px-2 py-1 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded text-gray-900 dark:text-white"
                            >
                              <option value="">AI: {aiLabel || 'Uncategorized'}</option>
                              {sortedCategories.map((cat) => {
                                const parentName = cat.parent_id ? parentById[cat.parent_id]?.name : null;
                                const label = parentName ? `${parentName} > ${cat.name}` : cat.name;
                                return (
                                  <option key={cat.id} value={cat.id}>
                                    {label}
                                  </option>
                                );
                              })}
                            </select>
                              );
                            })()}
                          </dd>
                        </div>
                        <div>
                          <dt className="inline text-gray-500 dark:text-gray-500">Price: </dt>
                          <dd className="inline">${item.price_per_unit}</dd>
                        </div>
                        <div className="col-span-2">
                          <dt className="inline text-gray-500 dark:text-gray-500 mr-2">Inventory: </dt>
                          <dd className="inline">
                            <select
                              value={itemInventories[index] || selectedInventoryId || ''}
                              onChange={(e) => setItemInventories({ ...itemInventories, [index]: parseInt(e.target.value) })}
                              className="text-sm px-2 py-1 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded text-gray-900 dark:text-white"
                            >
                              {!selectedInventoryId && <option value="">No Inventory</option>}
                              {inventories.map((inv) => (
                                <option key={inv.id} value={inv.id}>
                                  {inv.name}
                                </option>
                              ))}
                            </select>
                          </dd>
                        </div>
                      </dl>
                      {Array.isArray(item.tags) && item.tags.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1">
                          {item.tags.map((tag, i) => (
                            <span
                              key={i}
                              className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-gray-100 dark:bg-gray-700 text-gray-800 dark:text-gray-200"
                            >
                              {tag}
                            </span>
                          ))}
                        </div>
                      )}
                      {item.duplicate && (
                        <div className="mt-2 p-2 bg-yellow-100 dark:bg-yellow-900/30 rounded text-sm text-yellow-800 dark:text-yellow-200">
                          <strong>Duplicate detected:</strong> {item.duplicate.match_reason}
                          <br />
                          Existing item: {item.duplicate.existing_title} (ID: {item.duplicate.existing_item_id})
                        </div>
                      )}
                    </div>
                  </div>
                </div>
                        </div>
                      ))}
                    </div>
                  </div>
                );
              });
            })()}
          </div>

          {/* Import Button */}
          <button
            onClick={handleImport}
            disabled={importing || selectedItems.size === 0}
            className="w-full inline-flex justify-center items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-green-600 dark:bg-green-700 hover:bg-green-700 dark:hover:bg-green-600 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500 disabled:bg-gray-400 dark:disabled:bg-gray-600 disabled:cursor-not-allowed"
          >
            {importing ? (
              <>
                <svg className="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                Importing...
              </>
            ) : (
              `Import ${selectedItems.size} Selected Items`
            )}
          </button>
        </div>
      )}

      {/* Duplicate Review Modal */}
      {showDuplicateModal && preview && (
        <DuplicateReviewModal
          duplicates={Array.from(selectedItems)
            .map(index => ({ item: preview.items[index], index }))
            .filter(({ item }) => item.duplicate)}
          onResolve={handleDuplicateResolve}
          onCancel={() => setShowDuplicateModal(false)}
        />
      )}
    </div>
  );
};

export default UniversalInput;
