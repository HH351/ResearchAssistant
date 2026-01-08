from pydantic import BaseModel, EmailStr, Field
"""
"""
from typing import Optional, List, Any
from datetime import datetime

# ============ 用户相关 ============
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    user_id: str  # Bohrium 用户 ID（用户可见）
    email: Optional[str]
    full_name: Optional[str]
    avatar_url: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

# ============ 论文相关 ============
class PaperSearch(BaseModel):
    query: str
    limit: int = 20
    offset: int = 0

class PaperCreate(BaseModel):
    workspace_id: str
    title: str
    authors: Optional[List] = None
    abstract: Optional[str] = None
    publication_year: Optional[int] = None
    venue: Optional[str] = None
    citation_count: int = 0
    pdf_url: Optional[str] = None
    semantic_scholar_id: Optional[str] = None

class PaperResponse(BaseModel):
    id: str
    workspace_id: str
    title: str
    authors: Optional[List[dict]]
    abstract: Optional[str]
    publication_year: Optional[int]
    venue: Optional[str]
    citation_count: int
    pdf_url: Optional[str]
    pdf_storage_url: Optional[str]
    effective_pdf_url: Optional[str]  # 有效的PDF URL: 优先pdf_url, 否则从pdf_storage_url构造
    semantic_scholar_id: Optional[str]
    has_pdf: bool = False  # PDF可用性标志
    pdf_source_type: Optional[str] = None  # PDF来源类型: "local" | "remote" | null
    mindmap_task_id: Optional[str] = None  # 正在进行的思维导图生成任务ID
    has_mindmap: bool = False  # 是否已有思维导图数据
    mindmap_node_count: int = 0  # 思维导图节点数量
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class PaperUploadResponse(BaseModel):
    uploaded_count: int
    failed_count: int
    papers: List[PaperResponse]
    errors: List[dict]

    class Config:
        from_attributes = True

# ============ 思维导图相关 ============
class MindmapNodeResponse(BaseModel):
    id: str
    paper_id: str
    node_id: Optional[str]
    level: int
    node_type: Optional[str]
    title: str
    content: Optional[str]
    tags: Optional[List[str]]
    emoji: Optional[str]
    bounding_box: Optional[dict]
    page_number: Optional[int]
    parent_node_id: Optional[str]
    order_index: int
    position_x: Optional[float]
    position_y: Optional[float]
    created_at: datetime
    
    class Config:
        from_attributes = True

class ParsePDFRequest(BaseModel):
    paper_id: str
    pdf_url: Optional[str] = None
    force: bool = False  # 强制重新提交，忽略去重缓存
    force: bool = False  # 强制重新提交，忽略去重缓存

# ============ 对话相关 ============
class ChatRequest(BaseModel):
    paper_id: str
    node_id: Optional[str] = None
    question: str
    context: Optional[str] = None
    conversation_type: str = "qa"
    session_id: str
    generate_title: bool = False

class ConversationResponse(BaseModel):
    id: str
    paper_id: str
    node_id: Optional[str]
    user_id: str
    session_id: Optional[str]
    role: str
    content: str
    conversation_type: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

# ============ 会话管理相关 ============
class SessionCreate(BaseModel):
    paper_id: str
    node_id: Optional[str] = None
    conversation_type: str = "qa"
    title: Optional[str] = None

class SessionUpdate(BaseModel):
    title: str

class SessionResponse(BaseModel):
    id: str
    paper_id: str
    user_id: str
    node_id: Optional[str]
    conversation_type: str
    title: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

# ============ 想法卡片相关 ============
class IdeaCardCreate(BaseModel):
    workspace_id: str
    title: str
    description: Optional[str] = None
    methodology: Optional[str] = None
    related_paper_ids: List[str] = []
    novelty_score: Optional[int] = Field(None, ge=1, le=5)
    feasibility_score: Optional[int] = Field(None, ge=1, le=5)
    is_important: bool = False

class IdeaCardResponse(BaseModel):
    id: str
    workspace_id: str
    user_id: str
    title: str
    description: Optional[str]
    methodology: Optional[str]
    related_paper_ids: List[str]
    novelty_score: Optional[int]
    feasibility_score: Optional[int]
    is_important: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class AIIdeaRequest(BaseModel):
    """Request model for AI idea generation based on single paper"""
    paper_id: str  # 单篇论文ID
    constraints: Optional[str] = None  # 用户输入的约束条件

# ============ Idea Generation Task (InternAgent Integration) ============
class TaskConfig(BaseModel):
    """Task configuration for InternAgent idea generation"""
    task_description: Optional[str] = None  # 由domain拼接成的prompt
    domain: str  # 研究领域（工作区的title or 文章关键词）
    background: str  # 背景知识（文章摘要等）
    constraints: Optional[List[str]] = None  # 约束条件（用户输入信息）

class TaskStatusResponse(BaseModel):
    """Response for task status polling"""
    task_id: str
    status: str  # pending, running, awaiting_feedback, completed, failed
    current_progress: Optional[str] = None
    current_ideas: Optional[str] = None  # Generated ideas when awaiting_feedback or completed
    message: Optional[str] = None

class TaskFeedbackRequest(BaseModel):
    """Request for submitting user feedback to InternAgent"""
    feedback: dict  # Contains 'content' field with user feedback string

class IdeaGenerationTaskCreate(BaseModel):
    """Request to generate research ideas via InternAgent"""
    task_config: TaskConfig

class IdeaGenerationTaskResponse(BaseModel):
    """Response after submitting idea generation task"""
    task_id: str
    message: str
    status_url: str

class NoveltyCheckRequest(BaseModel):
    idea_title: str
    idea_description: Optional[str] = None

# ============ 工作空间相关 ============
class WorkspaceCreate(BaseModel):
    name: str
    description: Optional[str] = None

class WorkspaceResponse(BaseModel):
    id: str
    user_id: str
    name: str
    description: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

# ============ 搜索代理相关 ============
class SourceProgress(BaseModel):
    """Individual source progress status"""
    source: str
    status: str  # querying|completed|failed
    result_count: Optional[int] = None
    error: Optional[str] = None

class ProgressInfo(BaseModel):
    """Overall search progress information"""
    overall_percent: int
    stage: str  # created|parsing|searching|ranking|completed|failed
    stage_description: str
    sources: Optional[List[SourceProgress]] = None

class TaskStatus(BaseModel):
    """Search task status response"""
    task_id: str
    status: str  # created|parsing|searching|ranking|completed|failed
    progress: Optional[ProgressInfo] = None
    results: Optional[dict] = None  # Present when completed
    error: Optional[str] = None  # Present when failed

class SearchAgentPaper(BaseModel):
    """Paper result from search agent service"""
    paper_id: str
    title: str
    authors: List[dict]
    publication_year: Optional[int] = None
    venue: Optional[str] = None
    abstract: Optional[str] = None
    citation_count: int = 0
    influential_citations: Optional[int] = None
    first_author_hindex: Optional[int] = None
    pdf_url: Optional[str] = None
    open_access: bool = False
    source: str  # semantic_scholar|openalex|arxiv|pubmed
    relevance_score: Optional[float] = None

class SearchAgentResult(BaseModel):
    """Complete search result from search agent"""
    query: str
    max_results: int
    papers: List[SearchAgentPaper]
    total_found: int
    sources_queried: List[str]

class PaperSearchResult(BaseModel):
    """Enhanced paper search result with agent metadata - normalized for frontend"""
    id: Optional[str] = None
    title: str
    authors: Optional[List[str]] = None  # Array of author names
    abstract: Optional[str] = None
    publication_year: Optional[int] = None
    doi: Optional[str] = None
    venue: Optional[str] = None
    url: Optional[str] = None
    pdf_url: Optional[str] = None
    citation_count: Optional[int] = None
    influential_citations: Optional[int] = None
    open_access: Optional[bool] = None
    publication_types: Optional[List[str]] = None
    publication_date: Optional[str] = None
    fields_of_study: Optional[List[str]] = None
    first_author_hindex: Optional[int] = None
    # Legacy/compatibility fields
    semantic_scholar_id: Optional[str] = None
    source: Optional[str] = None
    relevance_score: Optional[float] = None

# ============ 通用响应 ============
class SuccessResponse(BaseModel):
    success: bool = True
    message: str
    data: Optional[Any] = None

class ErrorResponse(BaseModel):
    error: dict
