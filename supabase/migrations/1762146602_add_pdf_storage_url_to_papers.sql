-- Migration: add_pdf_storage_url_to_papers
-- Created at: 1762146602

ALTER TABLE papers
ADD COLUMN IF NOT EXISTS pdf_storage_url TEXT;;