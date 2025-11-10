-- Migration: add_mindmap_enhanced_fields
-- Created at: 1762152038


-- 为 mindmap_nodes 表添加新字段
ALTER TABLE mindmap_nodes 
ADD COLUMN IF NOT EXISTS node_id TEXT,
ADD COLUMN IF NOT EXISTS tags TEXT[],
ADD COLUMN IF NOT EXISTS emoji TEXT,
ADD COLUMN IF NOT EXISTS order_index INTEGER DEFAULT 0;

-- 创建索引以提高查询性能
CREATE INDEX IF NOT EXISTS idx_mindmap_nodes_node_id ON mindmap_nodes(node_id);
CREATE INDEX IF NOT EXISTS idx_mindmap_nodes_paper_id ON mindmap_nodes(paper_id);

-- 创建思维导图总结表
CREATE TABLE IF NOT EXISTS mindmap_summaries (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  paper_id UUID NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
  summary_id TEXT NOT NULL,
  label TEXT NOT NULL,
  parent_node_id TEXT NOT NULL,
  start_index INTEGER NOT NULL,
  end_index INTEGER NOT NULL,
  created_at TIMESTAMP DEFAULT NOW()
);

-- 创建思维导图箭头表
CREATE TABLE IF NOT EXISTS mindmap_arrows (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  paper_id UUID NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
  arrow_id TEXT NOT NULL,
  label TEXT NOT NULL,
  from_node_id TEXT NOT NULL,
  to_node_id TEXT NOT NULL,
  delta1 JSONB,
  delta2 JSONB,
  bidirectional BOOLEAN DEFAULT false,
  created_at TIMESTAMP DEFAULT NOW()
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_mindmap_summaries_paper_id ON mindmap_summaries(paper_id);
CREATE INDEX IF NOT EXISTS idx_mindmap_arrows_paper_id ON mindmap_arrows(paper_id);

-- 添加注释
COMMENT ON TABLE mindmap_summaries IS '思维导图总结节点表，用于总结多个子节点';
COMMENT ON TABLE mindmap_arrows IS '思维导图箭头连接表，用于显示节点间的关联关系';
COMMENT ON COLUMN mindmap_nodes.node_id IS 'LLM生成的节点ID（递增数字）';
COMMENT ON COLUMN mindmap_nodes.tags IS '节点标签：核心、案例、实践、金句';
COMMENT ON COLUMN mindmap_nodes.emoji IS '节点emoji表情';
COMMENT ON COLUMN mindmap_nodes.order_index IS '同级排序索引';
;