-- Migration: Add system_settings table for feature flags and configuration
-- Created: 2026-01-08
-- Description: Implements feature module system with toggles for projects, agents, etc.

-- Create system_settings table
CREATE TABLE IF NOT EXISTS system_settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key VARCHAR(100) NOT NULL UNIQUE,
    value TEXT,
    value_type VARCHAR(20) DEFAULT 'string' NOT NULL,  -- string, boolean, integer, json
    category VARCHAR(50),
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Create index on key for fast lookups
CREATE INDEX IF NOT EXISTS idx_system_settings_key ON system_settings(key);
CREATE INDEX IF NOT EXISTS idx_system_settings_category ON system_settings(category);

-- Pre-populate with default module flags
INSERT INTO system_settings (key, value, value_type, category, description) VALUES
    ('module.projects.enabled', 'false', 'boolean', 'modules', 'Enable Projects & BOM tracking system'),
    ('module.agents.enabled', 'true', 'boolean', 'modules', 'Enable MCP/Agent API access'),
    ('ui.theme', 'auto', 'string', 'ui', 'Color theme preference (light, dark, auto)'),
    ('ui.items_per_page', '50', 'integer', 'ui', 'Default number of items per page in lists');

-- Add trigger to update updated_at timestamp
CREATE TRIGGER IF NOT EXISTS update_system_settings_timestamp
AFTER UPDATE ON system_settings
BEGIN
    UPDATE system_settings SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;
