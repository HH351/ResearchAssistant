-- Migration: Add pdf_file_path column to papers table
-- Date: 2025-11-11
-- Description: Adds pdf_file_path column to store the absolute file system path for uploaded PDFs

USE research_assistant;

-- Add the missing column
ALTER TABLE `papers`
ADD COLUMN `pdf_file_path` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NULL
AFTER `pdf_storage_url`;

-- Verify the column was added
SHOW COLUMNS FROM `papers`;
