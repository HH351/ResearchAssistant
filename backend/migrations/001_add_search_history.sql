-- Migration: Add search_history table
-- Description: Tracks user search queries for analytics and history features
-- Created: 2025-11-16

-- Create search_history table
CREATE TABLE IF NOT EXISTS search_history (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    workspace_id VARCHAR(36) NULL,
    query TEXT NOT NULL,
    result_count INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Indexes for performance
    INDEX idx_search_history_user_id (user_id),
    INDEX idx_search_history_workspace_id (workspace_id),
    INDEX idx_search_history_created_at (created_at),

    -- Foreign key constraints
    CONSTRAINT fk_search_history_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,

    CONSTRAINT fk_search_history_workspace
        FOREIGN KEY (workspace_id) REFERENCES workspaces(id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Verify table creation
SELECT 'search_history table created successfully' AS status;
