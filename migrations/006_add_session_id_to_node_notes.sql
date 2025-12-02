-- Add session_id column to node_notes table for linking notes to chat sessions
ALTER TABLE node_notes ADD COLUMN session_id VARCHAR(36) DEFAULT NULL;
ALTER TABLE node_notes ADD INDEX idx_node_notes_session_id (session_id);
ALTER TABLE node_notes ADD CONSTRAINT fk_node_notes_session_id
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE SET NULL;
