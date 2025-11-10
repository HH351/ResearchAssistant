-- Migration: add_bounding_box_to_mindmap_nodes
-- Created at: 1762146600

ALTER TABLE mindmap_nodes
ADD COLUMN IF NOT EXISTS bounding_box JSONB,
ADD COLUMN IF NOT EXISTS page_number INTEGER;;