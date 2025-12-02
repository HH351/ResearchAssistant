export interface Workspace {
  id: string;
  user_id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface Paper {
  id: string;
  workspace_id: string;
  semantic_scholar_id: string | null;
  title: string;
  authors: any;
  abstract: string | null;
  publication_info: any;
  importance_score: number | null;
  pdf_url: string | null;
  pdf_storage_url: string | null;
  effective_pdf_url: string | null;  // 有效的PDF URL: 优先pdf_url, 否则从pdf_storage_url构造
  has_pdf?: boolean;
  pdf_source_type?: 'local' | 'remote' | null;
  citation_count: number;
  publication_year: number | null;
  venue: string | null;
  mindmap_task_id: string | null;  // 正在进行的思维导图生成任务ID
  has_mindmap?: boolean;
  mindmap_node_count?: number;
  created_at: string;
  updated_at: string;
}

export interface MindmapNode {
  id: string;
  paper_id: string;
  node_id: string | null; // LLM 生成的节点 ID
  level: number;
  node_type: string;
  title: string;
  summary: string | null;
  content: string | null;
  position_x: number | null;
  position_y: number | null;
  parent_node_id: string | null;
  color_code: string | null;
  bounding_box: number[] | null; // [x_min, y_min, x_max, y_max]
  page_number: number | null;
  tags: string[] | null; // 标签：核心、案例、实践、金句
  emoji: string | null; // emoji 图标
  order_index: number | null; // 排序索引
  created_at: string;
}

export interface MindmapSummary {
  id: string;
  paper_id: string;
  summary_id: string;
  summary_text: string;
  child_node_ids: string[];
  created_at: string;
}

export interface MindmapArrow {
  id: string;
  paper_id: string;
  arrow_id: string;
  from_node_id: string;
  to_node_id: string;
  label: string | null;
  delta1?: { x: number; y: number } | null;
  delta2?: { x: number; y: number } | null;
  bidirectional?: boolean | null;
  created_at: string;
}

export interface IdeaCard {
  id: string;
  workspace_id: string;
  paper_id: string | null;
  user_id: string;
  title: string;
  status: string;
  discussion_messages: any;
  methodology_draft: any;
  novelty_check_results: any;
  created_at: string;
  updated_at: string;
}

export interface Conversation {
  id: string;
  paper_id: string;
  node_id: string | null;
  user_id: string;
  messages: any;
  created_at: string;
  updated_at: string;
}

// 结构化搜索条件接口
export interface SearchFilters {
  keywords: string;           // 关键词 (必填)
  venue?: string;             // 发表期刊/会议
  resultLimit?: number;       // 返回数量
  timeRange?: string;         // 时间范围 (如: 2020-2024, 近三年, 最近6个月)
  publicationType?: string;   // 出版类型 (如: journal, conference, preprint)
  minCitations?: number;      // 引用数下限
  sortBy?: string;            // 排序方式 (如: relevance, citations, date)
}
