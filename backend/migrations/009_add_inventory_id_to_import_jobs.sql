-- Migration: Add inventory_id to import_jobs table
-- Date: 2026-01-04
-- Purpose: Allow users to select destination inventory for AliExpress bulk imports

-- Add inventory_id column with default value of 1 (main inventory)
ALTER TABLE import_jobs ADD COLUMN inventory_id INTEGER DEFAULT 1;

-- Verify the column was added
-- PRAGMA table_info(import_jobs);
