import { useState } from 'react';
import { Inventory, Category } from '../types';

/**
 * Shared state interface for bulk import flows (AliExpress, Amazon)
 * Consolidates 18 duplicate state variables into single hook
 */
export interface ImportState {
  file: File | null;
  uploading: boolean;
  loadingPreview: boolean;
  executing: boolean;
  error: any;
  jobId: string | null;
  jobStatus: string;
  phase: string;
  previewData: any;
  selectedIndices: Set<number>;
  itemCategories: Record<number, string>;
  itemInventories: Record<number, number>;
  selectedInventoryId: number | undefined;
  forceReprocess: boolean;
  enableWriteLock: boolean;
  inventories: Inventory[];
  categories: Category[];
}

const initialState: ImportState = {
  file: null,
  uploading: false,
  loadingPreview: false,
  executing: false,
  error: null,
  jobId: null,
  jobStatus: '',
  phase: '',
  previewData: null,
  selectedIndices: new Set(),
  itemCategories: {},
  itemInventories: {},
  selectedInventoryId: undefined,
  forceReprocess: false,
  enableWriteLock: true,
  inventories: [],
  categories: [],
};

/**
 * Custom hook for managing bulk import state
 * Used by AliExpressImport and AmazonImport to reduce duplication
 *
 * @returns {Object} State management object with helpers
 * @returns {ImportState} state - Current import state
 * @returns {Function} setState - Direct state setter (for complex updates)
 * @returns {Function} reset - Reset to initial state
 * @returns {Function} setField - Update single field helper
 */
export const useImportState = () => {
  const [state, setState] = useState<ImportState>(initialState);

  /**
   * Reset state to initial values
   * Used after successful import or cancel
   */
  const reset = () => setState({ ...initialState });

  /**
   * Update a single field in state
   * @param field - Field name to update
   * @param value - New value for field
   */
  const setField = <K extends keyof ImportState>(field: K, value: ImportState[K]) =>
    setState(prev => ({ ...prev, [field]: value }));

  /**
   * Update multiple fields at once
   * @param updates - Partial state object with fields to update
   */
  const setFields = (updates: Partial<ImportState>) =>
    setState(prev => ({ ...prev, ...updates }));

  return {
    state,
    setState,
    reset,
    setField,
    setFields
  };
};

export default useImportState;
