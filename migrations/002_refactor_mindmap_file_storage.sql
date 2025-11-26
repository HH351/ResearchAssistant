-- Migration: Refactor Mindmap Storage to File System
-- Description: Add file path columns for content and bounding box storage
-- Date: 2025-11-25

-- Add new file path columns
ALTER TABLE mindmap_nodes
ADD COLUMN content_path VARCHAR(500) NULL COMMENT '内容文件相对路径（相对于MINDMAP_STORAGE_DIR）',
ADD COLUMN bounding_box_path VARCHAR(500) NULL COMMENT '边界框JSON文件相对路径（相对于MINDMAP_STORAGE_DIR）';

-- Drop old content and bounding_box columns (if they exist)
-- Note: Only run this after confirming no data loss
-- ALTER TABLE mindmap_nodes DROP COLUMN content;
-- ALTER TABLE mindmap_nodes DROP COLUMN bounding_box;

-- If you need to preserve old data, run this query first to check:
-- SELECT COUNT(*) FROM mindmap_nodes WHERE content IS NOT NULL OR bounding_box IS NOT NULL;
