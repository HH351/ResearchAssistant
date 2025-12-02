-- Add summary_dismissed column to sessions table
-- When user deletes a session summary note, this flag is set to True
-- to prevent auto-generating summaries for that session
ALTER TABLE sessions ADD COLUMN summary_dismissed BOOLEAN DEFAULT FALSE;
