from sqlalchemy import Column, String, Integer, Text, DateTime, Boolean, ForeignKey, JSON, Float, CheckConstraint, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class User(Base):
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(255), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=True, index=True)
    hashed_password = Column(String(255), nullable=True)
    full_name = Column(String(255))
    avatar_url = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    workspaces = relationship("Workspace", back_populates="user", cascade="all, delete-orphan")
    user_settings = relationship("UserSettings", back_populates="user", uselist=False, cascade="all, delete-orphan")
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")
    idea_cards = relationship("IdeaCard", back_populates="user", cascade="all, delete-orphan")


class UserSettings(Base):
    __tablename__ = "user_settings"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    llm_api_key = Column(Text)
    semantic_scholar_api_key = Column(Text)
    default_mindmap_layout = Column(String(50), default="horizontal")
    ai_language_preference = Column(String(10), default="zh")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    user = relationship("User", back_populates="user_settings")


class Workspace(Base):
    __tablename__ = "workspaces"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    user = relationship("User", back_populates="workspaces")
    papers = relationship("Paper", back_populates="workspace", cascade="all, delete-orphan")
    idea_cards = relationship("IdeaCard", back_populates="workspace", cascade="all, delete-orphan")


class Paper(Base):
    __tablename__ = "papers"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(Text, nullable=False)
    authors = Column(JSON)
    abstract = Column(Text)
    publication_year = Column(Integer)
    venue = Column(String(255))
    citation_count = Column(Integer, default=0)
    pdf_url = Column(Text)  # 在线PDF的URL（如 arxiv.org/pdf/...）
    pdf_storage_url = Column(Text)  # API endpoint路径（如 /papers/xxx/pdf）
    pdf_file_path = Column(Text)  # 实际文件系统的绝对路径（如 /mnt/data/uploads/file.pdf）
    semantic_scholar_id = Column(String(255), index=True)
    mindmap_task_id = Column(String(100), nullable=True)  # 当前正在进行的思维导图生成任务ID
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    workspace = relationship("Workspace", back_populates="papers")
    mindmap_nodes = relationship("MindmapNode", back_populates="paper", cascade="all, delete-orphan")
    sessions = relationship("Session", back_populates="paper", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="paper", cascade="all, delete-orphan")
    mindmap_summaries = relationship("MindmapSummary", back_populates="paper", cascade="all, delete-orphan")
    mindmap_arrows = relationship("MindmapArrow", back_populates="paper", cascade="all, delete-orphan")
    node_notes = relationship("NodeNote", back_populates="paper", cascade="all, delete-orphan")
    figures = relationship("PaperFigure", back_populates="paper", cascade="all, delete-orphan")


class MindmapNode(Base):
    """Mindmap node model with file-based storage for large content.

    Content and bounding box data are stored in the file system (configured via
    MINDMAP_STORAGE_DIR) to avoid database size bloat and enable lazy loading.
    The @property decorators provide transparent backward compatibility.
    """
    __tablename__ = "mindmap_nodes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    node_id = Column(String(50))  # LLM生成的节点ID
    level = Column(Integer, nullable=False)
    node_type = Column(String(50))  # root, main, sub
    title = Column(String(500), nullable=False)

    # 文件路径列 - 替代原有的 content 和 bounding_box TEXT/JSON 列
    content_path = Column(String(500), nullable=True)  # 相对于 MINDMAP_STORAGE_DIR 的路径
    bounding_box_path = Column(String(500), nullable=True)  # 相对于 MINDMAP_STORAGE_DIR 的路径

    # Source ID 追踪 - 用于关联节点与PDF源块
    source_ids = Column(JSON)  # e.g., ["P1.B3", "P1.B8"] 表示覆盖 P1 页 B3~B8 块

    tags = Column(JSON)
    emoji = Column(String(10))
    page_number = Column(Integer)
    parent_node_id = Column(String(36), ForeignKey("mindmap_nodes.id", ondelete="CASCADE"), index=True)
    order_index = Column(Integer, default=0)
    position_x = Column(Float)
    position_y = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关系
    paper = relationship("Paper", back_populates="mindmap_nodes")
    parent = relationship("MindmapNode", remote_side=[id], backref="children")
    conversations = relationship("Conversation", back_populates="node", cascade="all, delete-orphan")
    sessions = relationship("Session", back_populates="node")

    # 惰性加载属性 - 透明地从文件系统加载内容，保持API向后兼容
    @property
    def content(self) -> str:
        """Lazy load content from file system.

        Returns empty string if file not found (graceful degradation).
        This property maintains backward compatibility with existing code.
        """
        from utils.file_storage import load_node_content
        return load_node_content(self.content_path) if self.content_path else ""

    @property
    def bounding_box(self):
        """Lazy load bounding box from file system.

        Returns None if file not found (graceful degradation).
        This property maintains backward compatibility with existing code.
        """
        from utils.file_storage import load_node_bounding_box
        return load_node_bounding_box(self.bounding_box_path) if self.bounding_box_path else None


class MindmapSummary(Base):
    __tablename__ = "mindmap_summaries"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    summary_id = Column(String(50))
    label = Column(Text, nullable=False)
    parent_node_id = Column(String(50))  # 使用LLM生成的node_id
    start_index = Column(Integer)
    end_index = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # 关系
    paper = relationship("Paper", back_populates="mindmap_summaries")


class MindmapArrow(Base):
    __tablename__ = "mindmap_arrows"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    arrow_id = Column(String(50))
    label = Column(String(255))
    from_node_id = Column(String(50))  # 使用LLM生成的node_id
    to_node_id = Column(String(50))
    delta1 = Column(JSON)
    delta2 = Column(JSON)
    bidirectional = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # 关系
    paper = relationship("Paper", back_populates="mindmap_arrows")


class Session(Base):
    __tablename__ = "sessions"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    node_id = Column(String(36), ForeignKey("mindmap_nodes.id", ondelete="SET NULL"))
    conversation_type = Column(String(50), nullable=False, default="qa", index=True)
    title = Column(String(500), nullable=False, default="新会话")
    summary_dismissed = Column(Boolean, default=False)  # 用户删除会话总结后标记为True，不再自动生成总结
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), index=True)

    # 关系
    paper = relationship("Paper", back_populates="sessions")
    user = relationship("User", back_populates="sessions")
    node = relationship("MindmapNode", back_populates="sessions")
    conversations = relationship("Conversation", back_populates="session", cascade="all, delete-orphan")


class Conversation(Base):
    __tablename__ = "conversations"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    node_id = Column(String(36), ForeignKey("mindmap_nodes.id", ondelete="CASCADE"))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(String(36), ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    role = Column(String(50), nullable=False)  # user, assistant
    content = Column(Text, nullable=False)
    conversation_type = Column(String(50))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # 关系
    paper = relationship("Paper", back_populates="conversations")
    node = relationship("MindmapNode", back_populates="conversations")
    user = relationship("User", back_populates="conversations")
    session = relationship("Session", back_populates="conversations")


class IdeaCard(Base):
    __tablename__ = "idea_cards"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(Text, nullable=False)
    description = Column(Text)
    methodology = Column(Text)
    related_paper_ids = Column(JSON, default=list)
    novelty_score = Column(Integer)
    feasibility_score = Column(Integer)
    is_important = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint('novelty_score >= 1 AND novelty_score <= 5', name='check_novelty_score'),
        CheckConstraint('feasibility_score >= 1 AND feasibility_score <= 5', name='check_feasibility_score'),
    )

    # 关系
    workspace = relationship("Workspace", back_populates="idea_cards")
    user = relationship("User", back_populates="idea_cards")


class SearchHistory(Base):
    __tablename__ = "search_history"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True, index=True)
    query = Column(Text, nullable=False)
    result_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    # 关系
    user = relationship("User", backref="search_history")
    workspace = relationship("Workspace", backref="search_history")


class NodeNote(Base):
    """用户对思维导图节点的笔记"""
    __tablename__ = "node_notes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    node_id = Column(String(50), nullable=False, index=True)  # LLM生成的node_id (如 "1-1", "2-3-1")
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(String(36), ForeignKey("sessions.id", ondelete="SET NULL"), index=True)  # 关联的会话ID
    note_text = Column(Text, nullable=False)
    note_type = Column(String(50), default="note")  # note, summary, qa, session_summary
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # 关系
    paper = relationship("Paper", back_populates="node_notes")
    user = relationship("User", backref="node_notes")
    session = relationship("Session", backref="session_notes")


class PaperFigure(Base):
    """Figure metadata extracted from papers via MinerU for visual summaries."""
    __tablename__ = "paper_figures"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    figure_number = Column(Integer, nullable=False)
    image_path = Column(String(500), nullable=False)  # Relative path to image file
    caption = Column(Text)
    page_number = Column(Integer)
    source_id = Column(String(20))  # e.g., "P1.B5" 表示来自 P1 页 B5 块
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关系
    paper = relationship("Paper", back_populates="figures")


class IdeaGenerationTask(Base):
    __tablename__ = "idea_generation_tasks"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(100), unique=True, nullable=False, index=True)  # InternAgent task ID
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(Enum('pending', 'running', 'awaiting_feedback', 'completed', 'failed', name='task_status'), nullable=False, default='pending')
    config = Column(JSON, nullable=False)  # Task config sent to InternAgent
    current_progress = Column(Text)  # Latest progress message
    ideas_result = Column(JSON)  # Final ideas when completed
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # 关系
    user = relationship("User", backref="idea_generation_tasks")
    workspace = relationship("Workspace", backref="idea_generation_tasks")
