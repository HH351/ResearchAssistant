-- Migration: Add node_notes table for user notes on mindmap nodes
-- Run: mysql -u root -p research_assistant < migrations/003_add_node_notes_table.sql

CREATE TABLE IF NOT EXISTS node_notes (
    id VARCHAR(36) PRIMARY KEY,
    paper_id VARCHAR(36) NOT NULL,
    node_id VARCHAR(50) NOT NULL,
    user_id VARCHAR(36) NOT NULL,
    note_text TEXT NOT NULL,
    note_type VARCHAR(50) DEFAULT 'note',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    INDEX idx_node_notes_paper_id (paper_id),
    INDEX idx_node_notes_node_id (node_id),
    INDEX idx_node_notes_user_id (user_id),
    INDEX idx_node_notes_paper_node (paper_id, node_id),

    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
