-- Migration: add_conversation_history_fields
-- Created at: 1762168210

-- Migration: 添加历史记录所需的字段
-- 创建时间: 2025-11-03

-- 1. 添加role字段（user或assistant）
ALTER TABLE conversations 
ADD COLUMN IF NOT EXISTS role VARCHAR(50) NOT NULL DEFAULT 'user';

-- 2. 添加content字段（消息内容）
ALTER TABLE conversations 
ADD COLUMN IF NOT EXISTS content TEXT NOT NULL DEFAULT '';

-- 3. 添加conversation_type字段，区分对话类型
ALTER TABLE conversations 
ADD COLUMN IF NOT EXISTS conversation_type VARCHAR(50) NOT NULL DEFAULT 'qa' 
CHECK (conversation_type IN ('qa', 'idea_generation'));

-- 4. 为提高查询性能，创建索引
CREATE INDEX IF NOT EXISTS idx_conversations_paper_id ON conversations(paper_id);
CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_type ON conversations(conversation_type);
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON conversations(created_at DESC);

-- 5. 为组合查询创建复合索引
CREATE INDEX IF NOT EXISTS idx_conversations_paper_user_type ON conversations(paper_id, user_id, conversation_type, created_at DESC);;