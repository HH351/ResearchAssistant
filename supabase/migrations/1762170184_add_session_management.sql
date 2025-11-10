-- Migration: add_session_management
-- Created at: 1762170184

-- 会话管理系统迁移
-- 创建sessions表用于管理对话会话

-- 创建sessions表
CREATE TABLE IF NOT EXISTS public.sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    paper_id UUID NOT NULL REFERENCES public.papers(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    node_id UUID REFERENCES public.mindmap_nodes(id) ON DELETE SET NULL,
    conversation_type VARCHAR(50) NOT NULL DEFAULT 'qa',
    title VARCHAR(500) NOT NULL DEFAULT '新会话',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 添加session_id到conversations表
ALTER TABLE public.conversations 
ADD COLUMN IF NOT EXISTS session_id UUID REFERENCES public.sessions(id) ON DELETE CASCADE;

-- 创建索引优化查询性能
CREATE INDEX IF NOT EXISTS idx_sessions_paper_id ON public.sessions(paper_id);
CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON public.sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_conversation_type ON public.sessions(conversation_type);
CREATE INDEX IF NOT EXISTS idx_sessions_updated_at ON public.sessions(updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_conversations_session_id ON public.conversations(session_id);

-- 启用RLS（行级安全）
ALTER TABLE public.sessions ENABLE ROW LEVEL SECURITY;

-- 创建RLS策略：用户只能访问自己的会话
CREATE POLICY "Users can view their own sessions"
    ON public.sessions FOR SELECT
    USING (auth.uid() = user_id);

CREATE POLICY "Users can create their own sessions"
    ON public.sessions FOR INSERT
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update their own sessions"
    ON public.sessions FOR UPDATE
    USING (auth.uid() = user_id);

CREATE POLICY "Users can delete their own sessions"
    ON public.sessions FOR DELETE
    USING (auth.uid() = user_id);

-- 添加注释
COMMENT ON TABLE public.sessions IS '会话管理表：存储用户的对话会话';
COMMENT ON COLUMN public.sessions.id IS '会话唯一标识符';
COMMENT ON COLUMN public.sessions.paper_id IS '关联的论文ID';
COMMENT ON COLUMN public.sessions.user_id IS '会话所属用户ID';
COMMENT ON COLUMN public.sessions.node_id IS '关联的思维导图节点ID（可选，NULL表示全局会话）';
COMMENT ON COLUMN public.sessions.conversation_type IS '对话类型：qa（问答）或idea_generation（生成Idea）';
COMMENT ON COLUMN public.sessions.title IS '会话标题';
COMMENT ON COLUMN public.sessions.created_at IS '会话创建时间';
COMMENT ON COLUMN public.sessions.updated_at IS '会话最后更新时间';
COMMENT ON COLUMN public.conversations.session_id IS '关联的会话ID';;