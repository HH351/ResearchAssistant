-- Migration: Add idea_generation_tasks table for InternAgent integration
-- Created: 2025-11-16
-- Description: Adds table to track async idea generation tasks submitted to InternAgent API

CREATE TABLE IF NOT EXISTS idea_generation_tasks (
    id VARCHAR(36) PRIMARY KEY,
    task_id VARCHAR(100) UNIQUE NOT NULL,
    user_id VARCHAR(36) NOT NULL,
    workspace_id VARCHAR(36) NOT NULL,
    status ENUM('pending', 'running', 'awaiting_feedback', 'completed', 'failed') NOT NULL DEFAULT 'pending',
    config JSON NOT NULL COMMENT 'Task configuration sent to InternAgent',
    current_progress TEXT COMMENT 'Latest progress message from InternAgent',
    ideas_result JSON COMMENT 'Final generated ideas when task completes',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    INDEX idx_task_id (task_id),
    INDEX idx_user_id (user_id),
    INDEX idx_workspace_id (workspace_id),
    INDEX idx_status (status),

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
