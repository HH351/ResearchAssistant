-- Migration 004: Add paper_figures table for visual summary feature
-- This table stores figure metadata extracted from papers via MinerU

CREATE TABLE IF NOT EXISTS paper_figures (
    id VARCHAR(36) PRIMARY KEY,
    paper_id VARCHAR(36) NOT NULL,
    figure_number INT NOT NULL,
    image_path VARCHAR(500) NOT NULL,
    caption TEXT,
    page_number INT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    INDEX idx_paper_figures_paper_id (paper_id),
    INDEX idx_paper_figures_figure_number (paper_id, figure_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
