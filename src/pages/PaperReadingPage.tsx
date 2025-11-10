import { useEffect, useState, useCallback, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Document, Page, pdfjs } from 'react-pdf';
import ReactFlow, {
  Node,
  Edge,
  Background,
  Controls,
  useNodesState,
  useEdgesState,
  Connection,
  addEdge,
  MarkerType,
  NodeProps,
} from 'reactflow';
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  ZoomIn,
  ZoomOut,
  ChevronDown,
  ChevronUp,
  MessageCircle,
  Lightbulb,
  Plus,
  Trash2,
  Pencil,
  PanelLeftClose,
  PanelLeftOpen,
  User,
  Bot,
} from 'lucide-react';
import { toast } from 'sonner';

import { supabase, supabaseUrl, supabaseAnonKey } from '../lib/supabase';
import { useAuth } from '../contexts/AuthContext';
import { MindmapNode, MindmapSummary, MindmapArrow } from '../types';

// Import Node Components
import 'reactflow/dist/style.css';

// Set up PDF.js worker
pdfjs.GlobalWorkerOptions.workerSrc = `//cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjs.version}/pdf.worker.min.js`;

// Custom Node Components
const CustomNode = ({ data }: NodeProps) => {
  return (
    <div className="px-4 py-2 shadow-md rounded-md bg-white border-2 border-neutral-200 min-w-[150px]">
      <div className="text-small font-semibold text-neutral-900">{data.title}</div>
      {data.summary && (
        <div className="text-caption text-neutral-600 mt-1">{data.summary}</div>
      )}
    </div>
  );
};

const nodeTypes = {
  custom: CustomNode,
};

export default function PaperReadingPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();

  // Paper state
  const [paper, setPaper] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  // PDF state
  const [numPages, setNumPages] = useState<number | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [scale, setScale] = useState(1.0);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const pdfContainerRef = useCallback((node: HTMLElement | null) => {
    // Handle PDF container ref if needed
  }, []);

  // PDF document load success handler
  const onDocumentLoadSuccess = ({ numPages }: { numPages: number }) => {
    setNumPages(numPages);
  };

  // Zoom functions
  const zoomIn = () => setScale(prev => Math.min(prev + 0.2, 2.0));
  const zoomOut = () => setScale(prev => Math.max(prev - 0.2, 0.5));

  // Mindmap state
  const [mindmapData, setMindmapData] = useState<MindmapNode[]>([]);
  const [summaries, setSummaries] = useState<MindmapSummary[]>([]);
  const [arrows, setArrows] = useState<MindmapArrow[]>([]);
  const [selectedNode, setSelectedNode] = useState<MindmapNode | null>(null);
  const [hasCoordinates, setHasCoordinates] = useState(false);
  const [mindmapCollapsed, setMindmapCollapsed] = useState(false);

  // Convert mindmap data to React Flow format
  const initialNodes: Node[] = mindmapData.map((node) => ({
    id: node.node_id || node.id,
    type: 'custom',
    position: {
      x: node.position_x || 0,
      y: node.position_y || 0,
    },
    data: {
      title: node.title,
      summary: node.summary || '',
      tags: node.tags || [],
    },
  }));

  const initialEdges: Edge[] = mindmapData
    .filter(node => node.parent_node_id)
    .map(node => ({
      id: `edge-${node.parent_node_id}-${node.node_id || node.id}`,
      source: node.parent_node_id,
      target: node.node_id || node.id,
      type: 'smoothstep',
      markerEnd: {
        type: MarkerType.ArrowClosed,
      },
    }));

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  // Chat state
  const [sessions, setSessions] = useState<any[]>([]);
  const [sessionsLoading, setSessionsLoading] = useState(true);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
  const [chatMessages, setChatMessages] = useState<any[]>([]);
  const [chatCollapsed, setChatCollapsed] = useState(false);
  const [chatMode, setChatMode] = useState<'qa' | 'idea_generation'>('qa');
  const [question, setQuestion] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [sessionsCollapsed, setSessionsCollapsed] = useState(false);
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState('');
  const chatContainerRef = useRef<HTMLDivElement>(null);

  // Highlight state
  const [highlightBoxes, setHighlightBoxes] = useState<any[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  // Auto-scroll chat
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [chatMessages]);

  // Handle node click
  const onNodeClick = useCallback((event: React.MouseEvent, node: Node) => {
    const mindmapNode = mindmapData.find(n => n.node_id === node.id || n.id === node.id);
    if (mindmapNode) {
      setSelectedNode(mindmapNode);
      setSelectedNodeId(mindmapNode.node_id || mindmapNode.id);
    }
  }, [mindmapData]);

  // Load paper data
  useEffect(() => {
    if (id) {
      loadPaper();
    }
  }, [id]);

  const loadPaper = async () => {
    try {
      const { data, error } = await supabase
        .from('papers')
        .select('*')
        .eq('id', id)
        .maybeSingle();

      if (error) throw error;
      if (data) {
        setPaper(data);
        setPdfUrl(data.pdf_url);
      }
    } catch (error) {
      console.error('Error loading paper:', error);
    } finally {
      setLoading(false);
    }
  };

  // Load mindmap data
  useEffect(() => {
    if (id) {
      loadMindmapData();
    }
  }, [id]);

  const loadMindmapData = async () => {
    try {
      const { data: nodesData, error: nodesError } = await supabase
        .from('mindmap_nodes')
        .select('*')
        .eq('paper_id', id)
        .order('order_index');

      if (nodesError) throw nodesError;
      setMindmapData(nodesData || []);

      const { data: summariesData, error: summariesError } = await supabase
        .from('mindmap_summaries')
        .select('*')
        .eq('paper_id', id);

      if (summariesError) throw summariesError;
      setSummaries(summariesData || []);

      const { data: arrowsData, error: arrowsError } = await supabase
        .from('mindmap_arrows')
        .select('*')
        .eq('paper_id', id);

      if (arrowsError) throw arrowsError;
      setArrows(arrowsData || []);

      const hasCoords = nodesData?.some(node => node.position_x !== null && node.position_y !== null);
      setHasCoordinates(!!hasCoords);

    } catch (error) {
      console.error('Error loading mindmap data:', error);
    }
  };

  // Load sessions
  const loadSessions = useCallback(async () => {
    if (!id) return;
    try {
      setSessionsLoading(true);
      const { data, error } = await supabase.functions.invoke('session-manager', {
        method: 'POST',
        body: {
          action: 'list',
          paper_id: id,
          conversation_type: chatMode,
        },
      });

      if (error) throw error;
      
      const sessionsData = Array.isArray(data?.data) ? data.data : [];
      setSessions(sessionsData);

    } catch (error) {
      console.error('Error loading sessions:', error);
      setSessions([]);
    } finally {
      setSessionsLoading(false);
    }
  }, [id, chatMode]);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  // Load chat history when a session is selected
  const loadChatHistory = useCallback(async (sessionId: string) => {
    if (!sessionId) return;
    setChatLoading(true);
    try {
      const { data, error } = await supabase
        .from('conversations')
        .select('*')
        .eq('session_id', sessionId)
        .order('created_at', { ascending: true });

      if (error) throw error;
      setChatMessages(data || []);
    } catch (error) {
      console.error('Error loading chat history:', error);
      setChatMessages([]);
    } finally {
      setChatLoading(false);
    }
  }, []);

  useEffect(() => {
    if (currentSessionId) {
      loadChatHistory(currentSessionId);
    } else {
      setChatMessages([]);
    }
  }, [currentSessionId, loadChatHistory]);

  // Handle highlight click
  const handleHighlightClick = (nodeId: string) => {
    const node = mindmapData.find(n => n.node_id === nodeId || n.id === nodeId);
    if (node) {
      setSelectedNode(node);
      setSelectedNodeId(node.node_id || node.id);
    }
  };

  // Create new session
  const createNewSession = async (): Promise<any | null> => {
    try {
      const { data, error } = await supabase.functions.invoke('session-manager', {
        method: 'POST',
        body: {
          paper_id: id,
          conversation_type: chatMode,
          node_id: selectedNode?.node_id || null,
          title: `New Session...`
        },
      });

      if (error) throw error;
      if (data?.data) {
        setSessions(prevSessions => [data.data, ...prevSessions]);
        setCurrentSessionId(data.data.id);
        setChatMessages([]);
        return data.data;
      }
      return null;
    } catch (error) {
      console.error('Error creating session:', error);
      return null;
    }
  };

  // Delete session
  const deleteSession = async (sessionId: string) => {
    try {
      const { error } = await supabase.functions.invoke('session-manager', {
        method: 'DELETE',
        body: {
          session_id: sessionId
        }
      });

      if (error) throw error;

      setSessions(prev => prev.filter(s => s.id !== sessionId));
      if (currentSessionId === sessionId) {
        setCurrentSessionId(null);
        setChatMessages([]);
      }
    } catch (error) {
      console.error('Error deleting session:', error);
      toast.error(`删除会话失败: ${error instanceof Error ? error.message : '未知错误'}`);
    }
  };

  const handleRenameStart = (session: any) => {
    setEditingSessionId(session.id);
    setEditingTitle(session.title);
  };

  const handleRenameSave = async () => {
    if (!editingSessionId || !editingTitle.trim()) {
      setEditingSessionId(null);
      return;
    }

    const originalSessions = [...sessions];
    const updatedSessions = sessions.map(s =>
      s.id === editingSessionId ? { ...s, title: editingTitle } : s
    );
    setSessions(updatedSessions);
    setEditingSessionId(null);

    try {
      const { error } = await supabase.functions.invoke('session-manager', {
        method: 'PATCH',
        body: {
          session_id: editingSessionId,
          title: editingTitle,
        },
      });
      if (error) throw error;
    } catch (error) {
      console.error('Failed to rename session:', error);
      setSessions(originalSessions); // Revert on error
      toast.error('重命名会话失败，请重试。');
    }
  };

  // Handle ask question with streaming
  const handleAskQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || chatLoading) return;

    let sessionId = currentSessionId;
    let isFirstMessage = false;

    setChatLoading(true);
    const currentQuestion = question;
    setQuestion('');

    const userMessage = { role: 'user', content: currentQuestion };
    setChatMessages(prev => [...prev, userMessage, { role: 'assistant', content: '' }]);

    try {
      if (!sessionId) {
        const newSession = await createNewSession();
        if (newSession) {
          sessionId = newSession.id;
          isFirstMessage = true;
        } else {
          throw new Error("Failed to create a new session.");
        }
      } else {
        isFirstMessage = chatMessages.length === 0;
      }

      const { data: { session } } = await supabase.auth.getSession();
      if (!session) throw new Error("Not authenticated");

      const response = await fetch(
        `${supabaseUrl}/functions/v1/chat-with-paper`,
        {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${session.access_token}`,
            'Content-Type': 'application/json',
            'apikey': supabaseAnonKey,
          },
          body: JSON.stringify({
            paper_id: id,
            node_id: selectedNode?.node_id || null,
            question: currentQuestion,
            session_id: sessionId,
            conversation_type: chatMode,
            context: selectedNode?.content || '',
            generate_title: isFirstMessage,
          }),
        }
      );

      if (!response.ok) {
        const errorText = await response.text();
        try {
          const errorJson = JSON.parse(errorText);
          throw new Error(errorJson.error?.message || 'Failed to get response.');
        } catch {
          throw new Error(errorText || 'Failed to get response.');
        }
      }

      if (!response.body) {
        throw new Error("Response body is empty.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value, { stream: true });
        setChatMessages(prev => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage && lastMessage.role === 'assistant') {
            const updatedMessage = { ...lastMessage, content: lastMessage.content + chunk };
            return [...prev.slice(0, -1), updatedMessage];
          }
          return prev;
        });
      }

      if (isFirstMessage && sessionId) {
        // Gracefully update the title without a full refresh
        try {
          const { data: updatedSession, error } = await supabase
            .from('sessions')
            .select('id, title, updated_at')
            .eq('id', sessionId)
            .single();

          if (error) throw error;

          if (updatedSession) {
            setSessions(prevSessions =>
              prevSessions.map(s =>
                s.id === sessionId ? { ...s, title: updatedSession.title, updated_at: updatedSession.updated_at } : s
              )
            );
          }
        } catch (fetchError) {
          console.error("Failed to fetch updated session title, falling back to full reload:", fetchError);
          await loadSessions(); // Fallback to old method on error
        }
      }

    } catch (error) {
      console.error('Error asking question:', error);
      setChatMessages(prev => {
        const lastMessage = prev[prev.length - 1];
        if (lastMessage && lastMessage.role === 'assistant') {
          const updatedMessage = { ...lastMessage, content: `Error: ${error instanceof Error ? error.message : 'Failed to get response.'}` };
          return [...prev.slice(0, -1), updatedMessage];
        }
        return prev;
      });
    } finally {
      setChatLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-body text-neutral-700">Loading...</div>
      </div>
    );
  }

  if (!paper) {
    return (
      <div className="h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-body text-neutral-700">Paper not found</div>
      </div>
    );
  }

  return (
    <div className="h-screen bg-neutral-50 flex flex-col">
      {/* Navigation bar */}
      <div className="bg-white border-b border-neutral-200 px-6 py-3 flex items-center space-x-4 shrink-0">
        <button
          onClick={() => navigate(-1)}
          className="text-neutral-700 hover:text-neutral-900"
        >
          <ArrowLeft className="w-5 h-5" />
        </button>
        <div className="flex-1 min-w-0">
          <h1 className="text-body font-semibold text-neutral-900 line-clamp-1">
            {paper.title}
          </h1>
          <div className="text-caption text-neutral-500">
            {paper.authors?.slice(0, 3).map((a: any) => a.name).join(', ')}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {hasCoordinates && (
            <div className="text-caption text-emerald-600 font-medium">
              Linked Highlighting
            </div>
          )}
          {mindmapData.some(n => n.tags && n.tags.length > 0) && (
            <div className="text-caption text-purple-600 font-medium">
              LLM Enhanced
            </div>
          )}
        </div>
      </div>

      {/* Main content area: Left PDF (50%) + Right Panel (50%) */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left: PDF viewer */}
        <div className="w-1/2 border-r border-neutral-200 flex flex-col bg-neutral-100">
          {/* PDF controls */}
          <div className="bg-white border-b border-neutral-200 px-4 py-2 flex items-center justify-between shrink-0">
            <div className="flex items-center space-x-3">
              <button
                onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
                disabled={currentPage <= 1}
                className="p-1 hover:bg-neutral-100 rounded disabled:opacity-50"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <span className="text-small text-neutral-700">
                {currentPage} / {numPages || '?'}
              </span>
              <button
                onClick={() => setCurrentPage(prev => Math.min(numPages || 1, prev + 1))}
                disabled={currentPage >= (numPages || 1)}
                className="p-1 hover:bg-neutral-100 rounded disabled:opacity-50"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
            
            <div className="flex items-center space-x-2">
              <button onClick={zoomOut} className="p-1 hover:bg-neutral-100 rounded">
                <ZoomOut className="w-4 h-4" />
              </button>
              <span className="text-small text-neutral-700">{Math.round(scale * 100)}%</span>
              <button onClick={zoomIn} className="p-1 hover:bg-neutral-100 rounded">
                <ZoomIn className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* PDF render area */}
          <div
            ref={pdfContainerRef}
            className="flex-1 overflow-auto p-4 flex flex-col items-center"
          >
            {pdfUrl ? (
              <Document
                file={pdfUrl}
                onLoadSuccess={onDocumentLoadSuccess}
                loading={<div className="text-small text-neutral-500">Loading PDF...</div>}
                error={<div className="text-small text-red-500">Failed to load PDF</div>}
              >
                <div className="relative">
                  <Page
                    pageNumber={currentPage}
                    scale={scale}
                    renderTextLayer={true}
                    renderAnnotationLayer={false}
                  />
                  
                  {/* Highlight overlay */}
                  {hasCoordinates && highlightBoxes
                    .filter(box => box.page === currentPage && box.nodeId === selectedNodeId)
                    .map((box, index) => {
                      const [xMin, yMin, xMax, yMax] = box.bbox;
                      return (
                        <div
                          key={index}
                          onClick={() => handleHighlightClick(box.nodeId)}
                          style={{
                            position: 'absolute',
                            left: `${xMin * scale}px`,
                            top: `${yMin * scale}px`,
                            width: `${(xMax - xMin) * scale}px`,
                            height: `${(yMax - yMin) * scale}px`,
                            backgroundColor: 'rgba(255, 215, 0, 0.3)',
                            border: '2px solid #FFD700',
                            cursor: 'pointer',
                            pointerEvents: 'auto',
                            transition: 'all 0.2s ease',
                          }}
                          className="hover:bg-yellow-400/40"
                        />
                      );
                    })}
                </div>
              </Document>
            ) : (
              <div className="flex-1 flex items-center justify-center">
                <div className="text-center">
                  <p className="text-body text-neutral-500 mb-2">PDF file not available</p>
                  <p className="text-small text-neutral-400">
                    Please parse the PDF from the paper details page to enable linked reading.
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right: Mindmap (top) + Chat Area (bottom) */}
        <div className="w-1/2 flex flex-col">
          {/* Top: Mindmap */}
          <div 
            className={`border-b border-neutral-200 relative transition-all duration-300 min-h-0 ${
              mindmapCollapsed ? 'h-12 flex-none' : 'flex-1'
            }`}
          >
            {/* Mindmap title bar */}
            <div className="absolute top-0 left-0 right-0 bg-white border-b border-neutral-200 px-4 py-2 flex items-center justify-between z-10">
              <h3 className="text-small font-semibold text-neutral-900">Paper Mindmap</h3>
              <button
                onClick={() => setMindmapCollapsed(!mindmapCollapsed)}
                className="p-1 hover:bg-neutral-100 rounded transition-colors"
                title={mindmapCollapsed ? 'Expand Mindmap' : 'Collapse Mindmap'}
              >
                {mindmapCollapsed ? (
                  <ChevronDown className="w-4 h-4 text-neutral-600" />
                ) : (
                  <ChevronUp className="w-4 h-4 text-neutral-600" />
                )}
              </button>
            </div>

            {/* Mindmap content */}
            <div className={`h-full pt-12 ${
              mindmapCollapsed ? 'hidden' : 'block'
            }`}>
              {mindmapData.length > 0 ? (
                <ReactFlow
                  nodes={nodes}
                  edges={edges}
                  nodeTypes={nodeTypes}
                  onNodesChange={onNodesChange}
                  onEdgesChange={onEdgesChange}
                  onNodeClick={onNodeClick}
                  fitView
                  className="bg-neutral-50"
                >
                  <Controls />
                  <Background />
                </ReactFlow>
              ) : (
                <div className="h-full flex items-center justify-center">
                  <p className="text-small text-neutral-400">Loading mindmap data...</p>
                </div>
              )}

              {/* Summary nodes display */}
              {summaries.length > 0 && selectedNode && (
                <div className="absolute bottom-4 left-4 right-4 bg-purple-50 border-2 border-purple-300 rounded-lg p-3 max-h-32 overflow-y-auto">
                  <div className="text-xs font-semibold text-purple-700 mb-1">Related Summaries</div>
                  {summaries
                    .filter(s => s.child_node_ids.includes(selectedNode.node_id || selectedNode.id))
                    .map((summary, idx) => (
                      <div key={idx} className="text-xs text-purple-900 mb-1">
                        {summary.summary_text}
                      </div>
                    ))}
                </div>
              )}
            </div>
          </div>

          {/* Bottom: Chat Area */}
          <div 
            className={`flex transition-all duration-300 overflow-hidden min-h-0 ${
              chatCollapsed ? 'h-12 flex-none' : 'flex-1'
            }`}
          >
            {/* Session list sidebar */}
            <div className={`bg-white flex flex-col border-r border-neutral-200 transition-all duration-300 ${
              sessionsCollapsed ? 'w-auto' : 'w-64'
            }`}>
              {/* Sessions header with + and collapse buttons */}
              <div className="px-3 py-2 border-b border-neutral-200">
                <div className="flex items-center justify-between">
                  <span className={`text-small font-medium text-neutral-700 ${sessionsCollapsed ? 'hidden' : ''}`}>
                    Session History
                  </span>
                  <div className={`flex items-center ${sessionsCollapsed ? 'w-full justify-center' : 'space-x-1'}`}>
                    <button
                      onClick={createNewSession}
                      className={`w-6 h-6 rounded-md bg-neutral-100 hover:bg-neutral-200 items-center justify-center transition-colors ${sessionsCollapsed ? 'hidden' : 'flex'}`}
                      title="New Session"
                    >
                      <Plus className="w-4 h-4 text-neutral-600" />
                    </button>
                    <button
                      onClick={() => setSessionsCollapsed(!sessionsCollapsed)}
                      className="w-6 h-6 rounded-md bg-neutral-100 hover:bg-neutral-200 flex items-center justify-center transition-colors"
                      title={sessionsCollapsed ? 'Expand Sessions' : 'Collapse Sessions'}
                    >
                      {sessionsCollapsed ? (
                        <PanelLeftOpen className="w-4 h-4 text-neutral-600" />
                      ) : (
                        <PanelLeftClose className="w-4 h-4 text-neutral-600" />
                      )}
                    </button>
                  </div>
                </div>
              </div>

              {/* Sessions list */}
              <div className={`flex-1 overflow-y-auto ${sessionsCollapsed ? 'hidden' : 'block'}`}>
                {sessionsLoading ? (
                  <div className="p-4 text-center text-small text-neutral-400">
                    Loading...
                  </div>
                ) : !Array.isArray(sessions) || sessions.length === 0 ? (
                  <div className="p-4 text-center text-small text-neutral-400">
                    No sessions yet
                  </div>
                ) : (
                  <div className="space-y-1 p-2">
                    {sessions.map((session) => (
                      <div
                        key={session.id}
                        className={`group relative p-3 rounded-lg cursor-pointer transition-colors ${
                          currentSessionId === session.id
                            ? 'bg-primary-50 border border-primary-200'
                            : 'hover:bg-neutral-50 border border-transparent'
                        }`}
                        onClick={() => {
                          if (editingSessionId !== session.id) {
                            setCurrentSessionId(session.id);
                          }
                        }}
                      >
                        {editingSessionId === session.id ? (
                          <input
                            type="text"
                            value={editingTitle}
                            onChange={(e) => setEditingTitle(e.target.value)}
                            onBlur={handleRenameSave}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') handleRenameSave();
                              if (e.key === 'Escape') setEditingSessionId(null);
                            }}
                            className="w-full px-2 py-1 border border-primary-300 rounded-md text-small focus:outline-none focus:ring-2 focus:ring-primary-500"
                            autoFocus
                          />
                        ) : (
                          <>
                            <p className="text-small font-medium text-neutral-900 line-clamp-2 pr-6">
                              {session.title}
                            </p>
                            <p className="text-caption text-neutral-500 mt-1">
                              {new Date(session.updated_at).toLocaleDateString('zh-CN')}
                            </p>
                            <div className="absolute top-2 right-2 flex items-center opacity-0 group-hover:opacity-100 transition-opacity">
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleRenameStart(session);
                                }}
                                className="p-1 hover:bg-neutral-200 rounded"
                                title="Rename Session"
                              >
                                <Pencil className="w-3.5 h-3.5 text-neutral-600" />
                              </button>
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  deleteSession(session.id);
                                }}
                                className="p-1 hover:bg-red-50 rounded"
                                title="Delete Session"
                              >
                                <Trash2 className="w-3.5 h-3.5 text-red-500" />
                              </button>
                            </div>
                          </>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Chat panel */}
            <div className="flex-1 bg-white flex flex-col">
              {/* Chat header */}
              <div className="border-b border-neutral-200 px-4 py-3 shrink-0">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    {/* Mode toggle */}
                    <div className="flex items-center space-x-1 mb-2">
                      <button
                        onClick={() => setChatMode('qa')}
                        className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-md text-small font-medium transition-colors ${
                          chatMode === 'qa'
                            ? 'bg-primary-500 text-white'
                            : 'text-neutral-600 hover:bg-neutral-100'
                        }`}
                      >
                        <MessageCircle className="w-3.5 h-3.5" />
                        <span>Q&A</span>
                      </button>
                      <button
                        onClick={() => setChatMode('idea_generation')}
                        className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-md text-small font-medium transition-colors ${
                          chatMode === 'idea_generation'
                            ? 'bg-purple-500 text-white'
                            : 'text-neutral-600 hover:bg-neutral-100'
                        }`}
                      >
                        <Lightbulb className="w-3.5 h-3.5" />
                        <span>Generate Idea</span>
                      </button>
                    </div>
                    
                    {selectedNode && (
                      <div className="mt-1">
                        <p className="text-caption text-neutral-500 line-clamp-2">
                          {selectedNode.summary}
                        </p>
                        {selectedNode.tags && selectedNode.tags.length > 0 && (
                          <div className="flex gap-1 mt-1">
                            {selectedNode.tags.map((tag, idx) => (
                              <span key={idx} className={`tag tag-${tag} px-2 py-0.5 rounded-full`}>
                                {tag}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center space-x-2 shrink-0">
                    <button
                      onClick={() => setChatCollapsed(!chatCollapsed)}
                      className="p-1 hover:bg-neutral-100 rounded transition-colors"
                      title={chatCollapsed ? 'Expand Chat' : 'Collapse Chat'}
                    >
                      {chatCollapsed ? (
                        <ChevronUp className="w-4 h-4 text-neutral-600" />
                      ) : (
                        <ChevronDown className="w-4 h-4 text-neutral-600" />
                      )}
                    </button>
                  </div>
                </div>
              </div>

              {/* Chat history */}
              <div
                ref={chatContainerRef}
                className={`flex-1 overflow-y-auto p-4 space-y-4 ${
                  chatCollapsed ? 'hidden' : 'block'
                }`}
              >
                {chatMessages.length === 0 ? (
                  <div className="h-full flex items-center justify-center">
                    <p className="text-small text-neutral-400">
                      {chatMode === 'qa'
                        ? (selectedNode ? 'Ask about this section' : 'Ask about the whole paper')
                        : (selectedNode ? 'Generate ideas based on this node' : 'Collaborate with AI to generate ideas')}
                    </p>
                  </div>
                ) : (
                  chatMessages.map((msg, idx) => (
                    <div
                      key={idx}
                      className={`flex items-start space-x-3 ${
                        msg.role === 'user' ? 'flex-row-reverse space-x-reverse' : ''
                      }`}
                    >
                      <div
                        className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${
                          msg.role === 'assistant'
                            ? 'bg-ai-accent text-white'
                            : 'bg-neutral-200 text-neutral-700'
                        }`}
                      >
                        {msg.role === 'assistant' ? (
                          <Bot className="w-4 h-4" />
                        ) : (
                          <User className="w-4 h-4" />
                        )}
                      </div>
                      <div
                        className={`p-3 rounded-lg max-w-[85%] ${
                          msg.role === 'user'
                            ? 'bg-primary-500 text-white rounded-br-none'
                            : 'bg-ai-bg text-neutral-900 rounded-bl-none'
                        }`}
                      >
                        {msg.role === 'assistant' && msg.content === '' && chatLoading && idx === chatMessages.length - 1 ? (
                          <div className="flex items-center space-x-1.5 py-1">
                            <span className="w-2 h-2 bg-neutral-400 rounded-full animate-pulse" style={{ animationDelay: '0s' }}></span>
                            <span className="w-2 h-2 bg-neutral-400 rounded-full animate-pulse" style={{ animationDelay: '0.2s' }}></span>
                            <span className="w-2 h-2 bg-neutral-400 rounded-full animate-pulse" style={{ animationDelay: '0.4s' }}></span>
                          </div>
                        ) : (
                          <p className="text-small whitespace-pre-wrap">{msg.content}</p>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>

              {/* Input box */}
              <div className={`border-t border-neutral-200 p-4 shrink-0 ${
                chatCollapsed ? 'hidden' : 'block'
              }`}>
                <form onSubmit={handleAskQuestion} className="flex space-x-2">
                  <input
                    type="text"
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder={
                      chatMode === 'qa'
                        ? (selectedNode ? "Ask about this section..." : "Ask about the whole paper...")
                        : (selectedNode ? "Generate ideas based on this concept..." : "Generate innovative ideas...")
                    }
                    className="flex-1 px-3 py-2 border border-neutral-300 rounded-md text-small focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
                  />
                  <button
                    type="submit"
                    disabled={chatLoading || !question.trim()}
                    className={`w-24 flex items-center justify-center px-4 py-2 text-white rounded-md text-small font-medium disabled:opacity-50 disabled:cursor-not-allowed transition-colors ${
                      chatMode === 'qa'
                        ? 'bg-primary-500 hover:bg-primary-600'
                        : 'bg-purple-500 hover:bg-purple-600'
                    }`}
                  >
                    {chatLoading ? 'Thinking...' : (chatMode === 'qa' ? 'Send' : 'Generate')}
                  </button>
                </form>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}