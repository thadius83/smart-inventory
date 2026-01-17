-- Migration: Add is_sensitive column to system_settings
-- Created: 2026-01-08
-- Description: Add encryption support for sensitive settings

-- Add is_sensitive column (defaults to false for existing rows)
ALTER TABLE system_settings ADD COLUMN is_sensitive BOOLEAN DEFAULT 0 NOT NULL;

-- Update column comment
-- (SQLite doesn't support column comments, but this documents the intent)

-- Example: Mark API keys as sensitive (if they exist)
-- UPDATE system_settings SET is_sensitive = 1 WHERE key LIKE '%.api_key' OR key LIKE '%.secret%';
