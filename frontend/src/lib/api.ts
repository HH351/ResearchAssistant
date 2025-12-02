/**
 * FastAPI 后端API客户端
 * 替代Supabase客户端
 */

// API基础配置
// 所有API请求使用 /api 前缀，避免与前端SPA路由冲突
export const API_BASE_URL = '/api';

const ABSOLUTE_URL_PATTERN = /^[a-zA-Z][a-zA-Z\d+\-.]*:/;

export const resolveApiAssetUrl = (url?: string | null): string | null => {
  if (!url) {
    return null;
  }
  if (ABSOLUTE_URL_PATTERN.test(url)) {
    return url;
  }
  const normalizedPath = url.startsWith('/') ? url : `/${url}`;
  return `${API_BASE_URL}${normalizedPath}`;
};

// API错误类
export class APIError extends Error {
  constructor(
    message: string,
    public status?: number,
    public data?: any
  ) {
    super(message);
    this.name = 'APIError';
  }
}

// 生成随机的 userId
function generateUserId(): string {
  return 'user-' + Math.random().toString(36).substring(2, 15) + Math.random().toString(36).substring(2, 15);
}

// 获取或创建 userId
function getOrCreateUserId(): string {
  // 尝试从 cookie 中获取
  const cookies = document.cookie.split(';');
  for (const cookie of cookies) {
    const [name, value] = cookie.trim().split('=');
    if (name === 'userId') {
      return decodeURIComponent(value);
    }
  }
  
  // 如果没有，在开发环境使用 0000000，生产环境生成随机 ID
  const isDev = import.meta.env.DEV || window.location.hostname === 'localhost';
  const newUserId = isDev ? '0000000' : generateUserId();
  
  // 设置 cookie，有效期 365 天
  const expires = new Date();
  expires.setDate(expires.getDate() + 365);
  document.cookie = `userId=${encodeURIComponent(newUserId)}; expires=${expires.toUTCString()}; path=/; SameSite=Lax`;
  return newUserId;
}

// 清除 userId
export function clearUserId(): void {
  document.cookie = 'userId=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;';
  localStorage.removeItem('user');
}

// 通用请求函数
async function request<T = any>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  // 确保 userId 存在
  getOrCreateUserId();

  const headers: Record<string, string> = {};

  // 如果是FormData，不设置Content-Type，让浏览器自动处理（包含boundary）
  if (!(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }

  // 合并自定义headers
  if (options.headers) {
    Object.entries(options.headers).forEach(([key, value]) => {
      if (typeof value === 'string') {
        headers[key] = value;
      }
    });
  }

  const url = `${API_BASE_URL}${endpoint}`;
  const config: RequestInit = {
    ...options,
    headers,
    credentials: 'include', // 包含 cookies
  };

  try {
    const response = await fetch(url, config);

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new APIError(
        error.detail || `请求失败: ${response.status}`,
        response.status
      );
    }

    // 处理空响应
    const contentType = response.headers.get('content-type');
    if (!contentType || !contentType.includes('application/json')) {
      return {} as T;
    }

    return await response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }
    throw new APIError(
      error instanceof Error ? error.message : '网络请求失败'
    );
  }
}

// HTTP方法封装
export const api = {
  get: <T = any>(endpoint: string) =>
    request<T>(endpoint, { method: 'GET' }),

  post: <T = any>(endpoint: string, data?: any) =>
    request<T>(endpoint, {
      method: 'POST',
      body: data instanceof FormData ? data : (data ? JSON.stringify(data) : undefined),
    }),

  put: <T = any>(endpoint: string, data?: any) =>
    request<T>(endpoint, {
      method: 'PUT',
      body: data instanceof FormData ? data : (data ? JSON.stringify(data) : undefined),
    }),

  patch: <T = any>(endpoint: string, data?: any) =>
    request<T>(endpoint, {
      method: 'PATCH',
      body: data instanceof FormData ? data : (data ? JSON.stringify(data) : undefined),
    }),

  delete: <T = any>(endpoint: string) =>
    request<T>(endpoint, { method: 'DELETE' }),
};

// 类型定义
export interface User {
  id: string;
  user_id?: string;  // Cookie-based user ID
  email?: string;
  full_name?: string;
  avatar_url?: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Workspace {
  id: string;
  name: string;
  description?: string;
  user_id: string;
  created_at: string;
  updated_at: string;
}

export interface Paper {
  id: string;
  workspace_id: string;
  title: string;
  authors?: any[];
  abstract?: string;
  publication_year?: number;
  venue?: string;
  citation_count?: number;
  importance_score?: number | null;
  pdf_url?: string;
  pdf_storage_url?: string;
  effective_pdf_url?: string | null;
  semantic_scholar_id?: string;
  has_pdf?: boolean;
  pdf_source_type?: 'local' | 'remote' | null;
  has_mindmap?: boolean;
  mindmap_node_count?: number;
  mindmap_task_id?: string | null;  // 正在进行的思维导图生成任务ID
  created_at: string;
  updated_at: string;
}

export interface MindmapNode {
  id: string;
  paper_id: string;
  node_id: string | null;
  level: number;
  node_type: string;
  title: string;
  summary?: string | null;
  content?: string | null;
  tags?: string[] | null;
  emoji?: string | null;
  parent_id?: string | null;
  parent_node_id?: string | null;
  position_x?: number | null;
  position_y?: number | null;
  color_code?: string | null;
  bounding_box?: any;
  page_number?: number | null;
  order_index?: number | null;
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

export interface NodeNote {
  id: string;
  paper_id: string;
  node_id: string;
  note_text: string;
  note_type: 'note' | 'summary' | 'qa' | 'session_summary';
  created_at: string;
  updated_at: string;
}

export interface Session {
  id: string;
  user_id: string;
  paper_id: string;
  title?: string;
  conversation_type: 'qa' | 'idea';
  created_at: string;
  updated_at: string;
}

export interface Conversation {
  id: string;
  session_id: string;
  paper_id: string;
  user_id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
}

export interface IdeaCard {
  id: string;
  workspace_id: string;
  user_id: string;
  title: string;
  description?: string;
  methodology?: string;
  related_paper_ids?: string[];
  novelty_score?: number;
  feasibility_score?: number;
  is_important: boolean;
  created_at: string;
  updated_at: string;
}

export interface IdeaGenerationTaskResponse {
  task_id: string;
  message: string;
  status_url: string;
}

export interface IdeaTaskStatus {
  task_id: string;
  status: 'pending' | 'running' | 'awaiting_feedback' | 'completed' | 'failed';
  current_progress?: string;
  current_ideas?: string;
  message?: string;
}

const normalizePaper = (paper: Paper): Paper => ({
  ...paper,
  effective_pdf_url: resolveApiAssetUrl(paper.effective_pdf_url),
  has_pdf: paper.has_pdf ?? Boolean(paper.pdf_url || paper.pdf_storage_url),
  has_mindmap: paper.has_mindmap,
  mindmap_node_count: paper.mindmap_node_count,
});

// 认证API
export const authAPI = {
  // 获取当前用户
  getMe: async (): Promise<User> => {
    return api.get<User>('/auth/me');
  },
  
  // 登出（清除 cookie）
  logout: () => {
    clearUserId();
  },
};

// 工作空间API
export const workspaceAPI = {
  // 创建工作空间
  create: (data: { name: string; description?: string }): Promise<Workspace> =>
    api.post('/workspaces/', data),
  
  // 列出工作空间
  list: (): Promise<Workspace[]> =>
    api.get('/workspaces/'),
  
  // 获取工作空间详情
  get: (id: string): Promise<Workspace> =>
    api.get(`/workspaces/${id}`),
  
  // 更新工作空间
  update: (id: string, data: { name?: string; description?: string }): Promise<Workspace> =>
    api.put(`/workspaces/${id}`, data),
  
  // 删除工作空间
  delete: (id: string): Promise<void> =>
    api.delete(`/workspaces/${id}`),
};

// 搜索API（新的多源搜索代理）
export interface SearchResult {
  query: string;
  count: number;
  results: Array<{
    id?: string;
    title: string;
    authors?: any[];
    abstract?: string;
    publication_year?: number;
    venue?: string;
    citation_count?: number;
    pdf_url?: string;
    semantic_scholar_id?: string;
    first_author_hindex?: number;
    influential_citations?: number;
    open_access?: boolean;
    source?: string;
    relevance_score?: number;
  }>;
}

export interface TaskStatus {
  task_id: string;
  status: 'created' | 'parsing' | 'searching' | 'ranking' | 'completed' | 'failed' | 'queued' | 'running';
  progress?: {
    overall_percent: number;
    stage: string;
    stage_description: string;
    sources?: Array<{
      source: string;
      status: string;
      result_count?: number;
      error?: string;
    }>;
  };
  results?: any;
  error?: string;
  // Queue-related fields (when ENABLE_TASK_QUEUE=true)
  search_task_id?: string;  // The actual search agent task ID after queue processing
  queue_position?: number;
  estimated_wait_seconds?: number;
  message?: string;
}

export interface CreateTaskResponse {
  task_id: string;
  query: string;
}

export const searchAPI = {
  // 创建异步搜索任务（不等待完成，立即返回task_id）
  createTask: (query: string, limit = 10, workspaceId?: string): Promise<CreateTaskResponse> =>
    api.post('/v1/search/tasks', { query, limit, workspace_id: workspaceId }),

  // 获取任务状态和进度
  getTaskStatus: (taskId: string): Promise<TaskStatus> =>
    api.get(`/v1/search/tasks/${taskId}`),

  // 搜索论文（同步等待完成，适用于不需要进度展示的场景）
  search: (query: string, limit = 10, workspaceId?: string): Promise<SearchResult> =>
    api.post('/v1/search', { query, limit, workspace_id: workspaceId }),
};

// 论文API
export const paperAPI = {
  // 搜索论文（旧接口，已迁移到使用Search Agent）
  search: (query: string, limit = 20, offset = 0): Promise<{ data: { papers: any[] } }> =>
    api.post('/papers/search', { query, limit, offset }),
  
  // 创建论文
  create: async (data: Partial<Paper>): Promise<Paper> => {
    const paper = await api.post<Paper>('/papers/', data);
    return normalizePaper(paper);
  },
  
  // 获取论文详情
  get: async (id: string): Promise<Paper> => {
    const paper = await api.get<Paper>(`/papers/${id}`);
    return normalizePaper(paper);
  },
  
  // 列出工作空间的论文
  listByWorkspace: async (workspaceId: string): Promise<{ data: Paper[] }> => {
    const result = await api.get<{ data: Paper[] }>(`/papers/workspace/${workspaceId}`);
    return {
      ...result,
      data: (result.data || []).map(normalizePaper),
    };
  },
  
  // 删除论文
  delete: (id: string): Promise<void> =>
    api.delete(`/papers/${id}`),

  // 更新论文信息
  update: async (id: string, data: Partial<Pick<Paper, 'title' | 'abstract' | 'authors' | 'venue' | 'publication_year'>>): Promise<Paper> => {
    const paper = await api.put<Paper>(`/papers/${id}`, data);
    return normalizePaper(paper);
  },

  // 上传论文PDF文件
  upload: async (workspaceId: string, files: File[]): Promise<{
    uploaded_count: number;
    failed_count: number;
    papers: Paper[];
    errors: Array<{filename: string; error: string}>;
  }> => {
    const formData = new FormData();
    formData.append('workspace_id', workspaceId);
    files.forEach(file => formData.append('files', file));

    const response = await api.post<{
      uploaded_count: number;
      failed_count: number;
      papers: Paper[];
      errors: Array<{filename: string; error: string}>;
    }>('/papers/upload', formData);

    return {
      ...response,
      papers: (response.papers || []).map(normalizePaper),
    };
  },
};

// 思维导图API
export const mindmapAPI = {
  // 解析PDF生成思维导图（异步模式，立即返回task_id）
  parse: (paperId: string, pdfUrl: string, force: boolean = false): Promise<{
    data: {
      task_id: string;
      status: string;
      message: string;
    }
  }> =>
    api.post('/mindmap/parse', { paper_id: paperId, pdf_url: pdfUrl, force }),

  // 查询思维导图生成进度
  getProgress: (taskId: string): Promise<{
    data: {
      task_id: string;
      status: 'pending' | 'processing' | 'completed' | 'failed';
      progress: number;
      message: string;
    }
  }> =>
    api.get(`/mindmap/progress/${taskId}`),

  // 完成思维导图生成，保存结果到数据库
  complete: (taskId: string, paperId: string): Promise<{
    data: {
      success: boolean;
      message: string;
      nodeCount: number;
    }
  }> =>
    api.post(`/mindmap/complete/${taskId}?paper_id=${paperId}`),

  // 获取思维导图节点
  getNodes: (paperId: string): Promise<MindmapNode[]> =>
    api.get(`/mindmap/${paperId}/nodes`),

  // 获取思维导图总结
  getSummaries: (paperId: string): Promise<any[]> =>
    api.get(`/mindmap/${paperId}/summaries`),

  // 获取思维导图箭头
  getArrows: (paperId: string): Promise<any[]> =>
    api.get(`/mindmap/${paperId}/arrows`),
};

// 节点笔记API
export const noteAPI = {
  // 获取论文的所有笔记
  getPaperNotes: (paperId: string): Promise<NodeNote[]> =>
    api.get(`/mindmap/${paperId}/notes`),

  // 获取特定节点的笔记
  getNodeNotes: (paperId: string, nodeId: string): Promise<NodeNote[]> =>
    api.get(`/mindmap/${paperId}/nodes/${nodeId}/notes`),

  // 创建节点笔记
  create: (paperId: string, nodeId: string, data: {
    note_text: string;
    note_type?: 'note' | 'summary' | 'qa';
  }): Promise<NodeNote> =>
    api.post(`/mindmap/${paperId}/nodes/${nodeId}/notes`, data),

  // 更新节点笔记
  update: (noteId: string, data: {
    note_text: string;
    note_type?: 'note' | 'summary' | 'qa';
  }): Promise<NodeNote> =>
    api.put(`/mindmap/notes/${noteId}`, data),

  // 删除节点笔记
  delete: (noteId: string): Promise<{ message: string }> =>
    api.delete(`/mindmap/notes/${noteId}`),
};

// 对话API
export const chatAPI = {
  // 发送消息（流式响应）
  sendMessage: async (data: {
    paper_id: string;
    node_id?: string;
    question: string;
    context?: string;
    conversation_type: 'qa' | 'idea';
    session_id?: string;
    generate_title?: boolean;
  }): Promise<ReadableStream<Uint8Array>> => {
    // 确保 userId 存在
    getOrCreateUserId();
    const response = await fetch(`${API_BASE_URL}/chat/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify(data),
    });
    
    if (!response.ok) {
      throw new APIError('发送消息失败', response.status);
    }
    
    if (!response.body) {
      throw new APIError('响应体为空');
    }
    
    return response.body;
  },
  
  // 获取对话历史
  getHistory: (sessionId: string): Promise<{ data: Conversation[] }> =>
    api.get(`/chat/history?session_id=${sessionId}`),

  // 总结Session对话
  summarizeSession: (sessionId: string): Promise<{
    success: boolean;
    message: string;
    skipped?: boolean;
    note?: {
      id: string;
      node_id: string;
      session_id?: string;
      note_text: string;
      note_type: string;
      created_at: string | null;
      updated_at: string | null;
    };
  }> => api.post(`/chat/sessions/${sessionId}/summarize`, {}),
};

// 会话API
export const sessionAPI = {
  // 创建会话
  create: (data: {
    paper_id: string;
    conversation_type: 'qa' | 'idea';
    title?: string;
  }): Promise<Session> =>
    api.post('/sessions/', data),
  
  // 列出会话
  list: (paperId?: string, conversationType?: 'qa' | 'idea'): Promise<Session[]> => {
    const params = new URLSearchParams();
    if (paperId) params.append('paper_id', paperId);
    if (conversationType) params.append('conversation_type', conversationType);
    return api.get(`/sessions/?${params.toString()}`);
  },
  
  // 更新会话
  update: (id: string, data: { title: string }): Promise<Session> =>
    api.patch(`/sessions/${id}`, data),
  
  // 删除会话
  delete: (id: string): Promise<void> =>
    api.delete(`/sessions/${id}`),
};

// 想法API
export const ideaAPI = {
  // 生成想法（基于单篇论文提交任务到Idea API）
  generate: (data: {
    paper_id: string;
    constraints?: string;
  }): Promise<IdeaGenerationTaskResponse> =>
    api.post('/ideas/generate', data),

  // 查询任务状态
  getTaskStatus: (taskId: string): Promise<IdeaTaskStatus> =>
    api.get(`/ideas/tasks/${taskId}`),

  // 提交用户反馈
  submitFeedback: (taskId: string, feedback: { content: string }): Promise<{
    task_id: string;
    message: string;
    status_url: string;
  }> =>
    api.post(`/ideas/tasks/${taskId}/feedback`, { feedback }),

  // 新颖性检查
  checkNovelty: (data: {
    idea_title: string;
    idea_description?: string;
  }): Promise<{ data: any }> =>
    api.post('/ideas/novelty-check', data),

  // 创建想法卡片
  createCard: (data: Partial<IdeaCard>): Promise<IdeaCard> =>
    api.post('/ideas/', data),

  // 列出想法卡片
  listCards: (workspaceId: string): Promise<IdeaCard[]> =>
    api.get(`/ideas/cards?workspace_id=${workspaceId}`),

  // 删除想法卡片
  deleteCard: (id: string): Promise<void> =>
    api.delete(`/ideas/${id}`),
};

export default api;
