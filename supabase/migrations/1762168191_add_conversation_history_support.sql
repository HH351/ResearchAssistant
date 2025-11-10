-- Migration: add_conversation_history_support
-- Created at: 1762168191

-- Migration: 支持问答和Idea生成的历史记录保存
-- 创建时间: 2025-11-03

-- 1. 修改conversations表，将node_id改为可空
ALTER TABLE conversations 
ALTER COLUMN node_id DROP NOT NULL;

-- 2. 添加paper_id字段，关联到papers表
ALTER TABLE conversations 
ADD COLUMN paper_id UUID NOT NULL REFERENCES papers(id) ON DELETE CASCADE;

-- 3. 添加conversation_type字段，区分对话类型
ALTER TABLE conversations 
ADD COLUMN conversation_type VARCHAR(50) NOT NULL DEFAULT 'qa' 
CHECK (conversation_type IN ('qa', 'idea_generation'));

-- 4. 为提高查询性能，创建索引
CREATE INDEX idx_conversations_paper_id ON conversations(paper_id);
CREATE INDEX idx_conversations_user_id ON conversations(user_id);
CREATE INDEX idx_conversations_type ON conversations(conversation_type);
CREATE INDEX idx_conversations_created_at ON conversations(created_at DESC);

-- 5. 为组合查询创建复合索引
CREATE INDEX idx_conversations_paper_user_type ON conversations(paper_id, user_id, conversation_type, created_at DESC);;