-- Migration: Add source_id tracking for figure filtering
-- Date: 2024-11-28
-- Purpose: Enable semantic matching between mindmap nodes and figures

-- Add source_ids column to mindmap_nodes (JSON array like ["P1.B3", "P1.B8"])
ALTER TABLE mindmap_nodes ADD COLUMN source_ids JSON DEFAULT NULL;

-- Add source_id column to paper_figures (single value like "P1.B5")
ALTER TABLE paper_figures ADD COLUMN source_id VARCHAR(20) DEFAULT NULL;

-- Add index for efficient filtering
CREATE INDEX idx_paper_figures_source_id ON paper_figures(source_id);
