-- Migration 012: Add Projects and BOM tables
-- Date: 2026-01-08
-- Description: Create projects and bom_items tables for Phase 2

-- Projects table
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(255) NOT NULL UNIQUE,
    description TEXT,
    status VARCHAR(20) DEFAULT 'planning',
    quantity INTEGER DEFAULT 1 NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
    started_at DATETIME,
    completed_at DATETIME,
    estimated_cost DECIMAL(10, 2),
    actual_cost DECIMAL(10, 2),
    notes TEXT,
    tags_text TEXT
);

-- BOM Items table (Bill of Materials)
CREATE TABLE IF NOT EXISTS bom_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    item_id INTEGER,
    item_title VARCHAR(500),
    quantity_needed INTEGER NOT NULL,
    quantity_allocated INTEGER DEFAULT 0,
    quantity_used INTEGER DEFAULT 0,
    estimated_cost_per_unit DECIMAL(10, 2),
    notes TEXT,
    is_optional BOOLEAN DEFAULT 0,
    category VARCHAR(255),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES items (id) ON DELETE SET NULL
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_bom_items_project ON bom_items(project_id);
CREATE INDEX IF NOT EXISTS idx_bom_items_item ON bom_items(item_id);
CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);

-- Sample data
INSERT INTO projects (name, description, status, estimated_cost, notes, tags_text, created_at) VALUES
    ('ESP32 Weather Station', 'Build an ESP32-based weather station with temperature, humidity, and pressure sensors', 'planning', 150.00, 'Initial prototype for outdoor deployment', 'esp32,iot,sensors', CURRENT_TIMESTAMP),
    ('Battery Pack Rebuild', 'Rebuild 12V battery pack using 18650 cells', 'in_progress', 85.00, 'Replacing old NiMH cells with lithium', 'battery,power,18650', CURRENT_TIMESTAMP),
    ('LED Matrix Display', 'Create 32x16 LED matrix display for notifications', 'completed', 45.50, 'Completed and working great', 'led,display,arduino', CURRENT_TIMESTAMP);
