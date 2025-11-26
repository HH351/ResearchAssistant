import { useEffect, useState, useCallback, useRef, useMemo, memo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Document, Page, pdfjs } from 'react-pdf';
import { useMindmapState } from '../hooks/useMindmapState';
import { calculateNodePositions, getVisibleNodes } from '../lib/mindmapLayout';
import CustomNode from '../components/mindmap/CustomNode';
import { MindmapControls } from '../components/mindmap/MindmapControls';
import { SummaryButtons } from '../components/SummaryButtons';
import ReactFlow, {
  Node,
  Edge,
  Background,
  Controls,
  ReactFlowInstance,
} from 'reactflow';
import type { Viewport } from 'reactflow';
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
  Loader2,
} from 'lucide-react';
import { toast } from 'sonner';

import { paperAPI, mindmapAPI, sessionAPI, chatAPI, ideaAPI, API_BASE_URL } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import type { MindmapNode, MindmapSummary, MindmapArrow } from '../lib/api';
import { PhotonBadge } from '../components/PhotonBadge';
import { usePaymentConfig } from '../hooks/usePaymentConfig';

// Import Node Components
import 'reactflow/dist/style.css';
import 'react-pdf/dist/Page/TextLayer.css';
import 'react-pdf/dist/Page/AnnotationLayer.css';

// Set up PDF.js worker - use reliable CDN
pdfjs.GlobalWorkerOptions.workerSrc = `https://unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.mjs`;

const nodeTypes = {
  custom: CustomNode,
};

// Node dimensions are now handled by ReactFlow's built-in fitView

type BoundingBox = [number, number, number, number];

type HighlightBox = {
  nodeId: string;
  page: number;
  bbox: BoundingBox;
};

type ParsedBoundingBox = {
  page?: number;
  bbox: BoundingBox;
};

const ensureOrderedBounds = (values: number[]): BoundingBox | null => {
  if (values.length !== 4 || values.some(value => !Number.isFinite(value))) {
    return null;
  }
  const [x1, y1, x2, y2] = values as BoundingBox;
  return [
    Math.min(x1, x2),
    Math.min(y1, y2),
    Math.max(x1, x2),
    Math.max(y1, y2),
  ];
};

const normalizeBoundingBox = (box: any): BoundingBox | null => {
  if (box == null) {
    return null;
  }

  if (typeof box === 'string') {
    try {
      const parsed = JSON.parse(box);
      return normalizeBoundingBox(parsed);
    } catch {
      return null;
    }
  }

  if (Array.isArray(box)) {
    if (box.length === 4) {
      const values = box.map(value => Number(value));
      return ensureOrderedBounds(values);
    }
    // Nested arrays (multiple boxes) are handled by extractBoundingBoxes
    return null;
  }

  if (typeof box === 'object') {
    const typedBox = box as Record<string, any>;

    const cornerKeySets = [
      ['x_min', 'y_min', 'x_max', 'y_max'],
      ['x1', 'y1', 'x2', 'y2'],
      ['left', 'top', 'right', 'bottom'],
    ] as const;

    for (const keys of cornerKeySets) {
      const values = keys.map(key => Number(typedBox[key]));
      const normalized = ensureOrderedBounds(values);
      if (normalized) {
        return normalized;
      }
    }

    const rectKeySets = [
      ['x', 'y', 'width', 'height'],
      ['left', 'top', 'width', 'height'],
    ] as const;

    for (const keys of rectKeySets) {
      const [xKey, yKey, widthKey, heightKey] = keys;
      const x = Number(typedBox[xKey]);
      const y = Number(typedBox[yKey]);
      const width = Number(typedBox[widthKey]);
      const height = Number(typedBox[heightKey]);
      if ([x, y, width, height].every(value => Number.isFinite(value))) {
        return ensureOrderedBounds([x, y, x + width, y + height]);
      }
    }

    if ('box' in typedBox) {
      return normalizeBoundingBox(typedBox.box);
    }
  }

  return null;
};

const extractBoundingBoxes = (boxData: any, fallbackPage?: number): ParsedBoundingBox[] => {
  if (boxData == null) {
    return [];
  }

  if (typeof boxData === 'string') {
    try {
      const parsed = JSON.parse(boxData);
      return extractBoundingBoxes(parsed, fallbackPage);
    } catch {
      return [];
    }
  }

  if (Array.isArray(boxData)) {
    const isNestedArray = Array.isArray(boxData[0]);
    if (isNestedArray) {
      return boxData
        .map(entry => normalizeBoundingBox(entry))
        .filter((bbox): bbox is BoundingBox => !!bbox)
        .map(bbox => ({ page: fallbackPage, bbox }));
    }

    const normalized = normalizeBoundingBox(boxData);
    return normalized ? [{ page: fallbackPage, bbox: normalized }] : [];
  }

  if (typeof boxData === 'object') {
    const typed = boxData as Record<string, any>;
    const numericEntries = Object.entries(typed).filter(
      ([key, value]) => !Number.isNaN(Number(key)) && value != null
    );

    if (numericEntries.length > 0) {
      const boxes: ParsedBoundingBox[] = [];
      numericEntries.forEach(([key, value]) => {
        const page = Number(key);
        if (Array.isArray(value) && Array.isArray(value[0])) {
          value.forEach(entry => {
            const normalized = normalizeBoundingBox(entry);
            if (normalized) {
              boxes.push({ page, bbox: normalized });
            }
          });
        } else {
          const normalized = normalizeBoundingBox(value);
          if (normalized) {
            boxes.push({ page, bbox: normalized });
          }
        }
      });

      if (boxes.length > 0) {
        return boxes;
      }
    }

    const nestedKeys = ['bbox', 'bounding_box', 'boxes', 'coordinates'];
    for (const nestedKey of nestedKeys) {
      if (nestedKey in typed) {
        const nestedBoxes = extractBoundingBoxes(typed[nestedKey], fallbackPage);
        if (nestedBoxes.length > 0) {
          return nestedBoxes;
        }
      }
    }

    const normalized = normalizeBoundingBox(boxData);
    return normalized ? [{ page: fallbackPage, bbox: normalized }] : [];
  }

  return [];
};

export default function PaperReadingPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { getCost } = usePaymentConfig();

  // Paper state
  const [paper, setPaper] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  // PDF loading progress
  const [pdfLoadingProgress, setPdfLoadingProgress] = useState(0);
  const [pdfLoadingStatus, setPdfLoadingStatus] = useState<string>('正在加载PDF...');
  const [pdfProxyFallbackUsed, setPdfProxyFallbackUsed] = useState(false);

  // PDF state
  const [numPages, setNumPages] = useState<number | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [scale, setScale] = useState(1.0);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [pdfSourceType, setPdfSourceType] = useState<'local' | 'remote' | null>(null);
  const [pdfBlobUrl, setPdfBlobUrl] = useState<string | null>(null);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [pdfError, setPdfError] = useState<string | null>(null);
  const pdfContainerRef = useRef<HTMLDivElement>(null);
  const pageRefs = useRef<Map<number, HTMLDivElement>>(new Map());

  // Performance optimization: only render visible pages + buffer
  const PAGE_BUFFER = 3; // Render 3 pages before and after current page
  const [visiblePageRange, setVisiblePageRange] = useState<{ start: number; end: number }>({ start: 1, end: 1 });

  // Fetch PDF: direct download for online sources, proxied JSON (base64) for local storage
  useEffect(() => {
    let cancelled = false;
    let blobUrl: string | null = null;

    const fetchPdfBlob = async () => {
      if (!pdfUrl) {
        setPdfBlobUrl(null);
        setPdfLoading(false);
        setPdfError(null);
        return;
      }

      const isAbsoluteHttpUrl = /^https?:/i.test(pdfUrl);
      const isDirectDownload = pdfSourceType === 'remote' && isAbsoluteHttpUrl;
      setPdfLoading(true);
      setPdfError(null);
      setPdfLoadingProgress(0);
      setPdfLoadingStatus('正在连接PDF源...');

      try {
        // Fetch with streaming to track real progress
        const fetchOptions: RequestInit = {
          cache: 'no-store',
        };

        if (!isDirectDownload) {
          fetchOptions.credentials = 'include';
          fetchOptions.headers = {
            'X-Requested-With': 'XMLHttpRequest'
          };
        }

        const response = await fetch(pdfUrl, fetchOptions);

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        // Get total size from Content-Length header
        const contentLength = response.headers.get('Content-Length');
        const totalSize = contentLength ? parseInt(contentLength, 10) : 0;

        if (!response.body) {
          throw new Error('Response body is null');
        }

        setPdfLoadingStatus('正在下载PDF数据...');
        setPdfLoadingProgress(5);

        // Read the stream with progress tracking
        const reader = response.body.getReader();
        const chunks: Uint8Array[] = [];
        let receivedLength = 0;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          if (cancelled) return;

          chunks.push(value);
          receivedLength += value.length;

          // Update progress based on actual bytes received
          if (totalSize > 0) {
            // Have Content-Length: show real percentage
            const progress = Math.min(Math.round((receivedLength / totalSize) * 90), 90);
            setPdfLoadingProgress(progress);
            const sizeMB = (receivedLength / 1024 / 1024).toFixed(1);
            const totalMB = (totalSize / 1024 / 1024).toFixed(1);
            setPdfLoadingStatus(`正在下载... ${sizeMB}MB / ${totalMB}MB`);
          } else {
            // No Content-Length: show downloaded size
            const sizeMB = (receivedLength / 1024 / 1024).toFixed(1);
            setPdfLoadingStatus(`正在下载... 已接收 ${sizeMB}MB`);
            // Estimate progress based on typical PDF sizes (assume ~5MB average)
            const estimatedProgress = Math.min(Math.round((receivedLength / (5 * 1024 * 1024)) * 70), 70);
            setPdfLoadingProgress(Math.max(10, estimatedProgress));
          }
        }

        if (cancelled) return;

        setPdfLoadingStatus('正在处理PDF数据...');
        setPdfLoadingProgress(92);

        // Combine chunks into single array
        const allChunks = new Uint8Array(receivedLength);
        let position = 0;
        for (const chunk of chunks) {
          allChunks.set(chunk, position);
          position += chunk.length;
        }

        if (isDirectDownload) {
          const blob = new Blob([allChunks.buffer], { type: 'application/pdf' });
          blobUrl = URL.createObjectURL(blob);
          setPdfBlobUrl(blobUrl);
          setPdfError(null);
          setPdfLoadingStatus('正在解析PDF...');
          setPdfLoadingProgress(50);
          return;
        }

        // Parse JSON from proxied response data
        const text = new TextDecoder().decode(allChunks);
        const json = JSON.parse(text);
        const base64Data = String(json?.data || '');

        if (!base64Data) {
          throw new Error('No PDF data in response');
        }

        setPdfLoadingStatus('正在解码PDF...');
        setPdfLoadingProgress(95);

        // Decode base64 in browser (IDM can't see this)
        const binaryString = atob(base64Data);
        const bytes = new Uint8Array(binaryString.length);
        for (let i = 0; i < binaryString.length; i++) {
          bytes[i] = binaryString.charCodeAt(i);
        }

        // Create blob from decoded bytes
        const blob = new Blob([bytes.buffer], { type: 'application/pdf' });
        blobUrl = URL.createObjectURL(blob);
        setPdfBlobUrl(blobUrl);
        setPdfError(null);
        // 下载完成，进入 PDF 解析阶段（50-100%）
        setPdfLoadingStatus('正在解析PDF...');
        setPdfLoadingProgress(50);
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to load PDF:', error);
          // If direct download fails due to CORS, fall back to proxy endpoint once
          const isCorsFailure = isDirectDownload && !pdfProxyFallbackUsed;
          if (isCorsFailure && id) {
            setPdfLoadingStatus('连接受限，切换代理加载...');
            setPdfProxyFallbackUsed(true);
            setPdfUrl(`${API_BASE_URL}/papers/${id}/pdf`);
            setPdfSourceType('local');
            return;
          }
          setPdfError(error instanceof Error ? error.message : '加载PDF失败');
        }
      } finally {
        if (!cancelled) {
          setPdfLoading(false);
        }
      }
    };

    fetchPdfBlob();

    return () => {
      cancelled = true;
      if (blobUrl) {
        URL.revokeObjectURL(blobUrl);
      }
    };
  }, [pdfUrl, pdfSourceType, id, pdfProxyFallbackUsed]);

  // Memoize PDF source to prevent unnecessary reloads
  const pdfSource = useMemo(() => {
    if (!pdfBlobUrl) return null;
    return { url: pdfBlobUrl };
  }, [pdfBlobUrl]);

  // PDF document load progress handler (50-100% range)
  const onDocumentLoadProgress = ({ loaded, total }: { loaded: number; total: number }) => {
    if (total > 0) {
      // Map to 50-100% range
      const progress = 50 + Math.round((loaded / total) * 50);
      setPdfLoadingProgress(Math.min(progress, 99));
      const loadedMB = (loaded / 1024 / 1024).toFixed(1);
      const totalMB = (total / 1024 / 1024).toFixed(1);
      setPdfLoadingStatus(`正在解析PDF... ${loadedMB}MB / ${totalMB}MB`);
    }
  };

  // PDF document load success handler
  const onDocumentLoadSuccess = ({ numPages }: { numPages: number }) => {
    setNumPages(numPages);
    // Initialize visible range to first page + buffer for smoother initial experience
    const initialEnd = Math.min(numPages, 1 + PAGE_BUFFER);
    setVisiblePageRange({ start: 1, end: initialEnd });
    // PDF 完全加载成功
    setPdfLoadingProgress(100);
    setPdfLoadingStatus('加载完成');
  };

  // Zoom functions
  const zoomIn = () => setScale(prev => Math.min(prev + 0.2, 2.5));
  const zoomOut = () => setScale(prev => Math.max(prev - 0.2, 0.5));

  // Track if mouse is over PDF container
  const [isMouseOverPDF, setIsMouseOverPDF] = useState(false);

  // Optimized zoom with RAF throttling for 60fps updates
  const zoomRAFRef = useRef<number | null>(null);
  const pendingScaleRef = useRef<number>(scale);
  const lastUpdateTimeRef = useRef<number>(0);

  // Ctrl + Mouse Wheel zoom handler (global to ensure preventDefault works)
  useEffect(() => {
    const handleWheel = (e: WheelEvent) => {
      // Only handle if mouse is over PDF container and Ctrl/Cmd is pressed
      if (isMouseOverPDF && (e.ctrlKey || e.metaKey)) {
        e.preventDefault(); // Prevent browser zoom
        e.stopPropagation(); // Stop event propagation

        // Calculate new scale immediately
        const zoomDelta = e.deltaY < 0 ? 0.1 : -0.1;
        pendingScaleRef.current = Math.max(0.5, Math.min(2.5, pendingScaleRef.current + zoomDelta));

        // Throttle updates to ~60fps using requestAnimationFrame
        if (!zoomRAFRef.current) {
          zoomRAFRef.current = requestAnimationFrame((currentTime) => {
            // Ensure minimum 16ms between updates (~60fps)
            if (currentTime - lastUpdateTimeRef.current >= 16) {
              setScale(pendingScaleRef.current);
              lastUpdateTimeRef.current = currentTime;
            }
            zoomRAFRef.current = null;
          });
        }
      }
    };

    // Add to document level with passive: false to ensure preventDefault works
    document.addEventListener('wheel', handleWheel, { passive: false });

    return () => {
      document.removeEventListener('wheel', handleWheel);
      if (zoomRAFRef.current) {
        cancelAnimationFrame(zoomRAFRef.current);
      }
    };
  }, [isMouseOverPDF]);

  // Sync pendingScaleRef when scale changes externally (button clicks)
  useEffect(() => {
    pendingScaleRef.current = scale;
  }, [scale]);

  // Scroll to specific page
  const scrollToPage = useCallback((pageNumber: number) => {
    const pageElement = pageRefs.current.get(pageNumber);
    if (pageElement && pdfContainerRef.current) {
      const container = pdfContainerRef.current;
      const elementTop = pageElement.offsetTop;
      const containerTop = container.offsetTop;

      container.scrollTo({
        top: elementTop - containerTop - 20, // 20px offset for better visibility
        behavior: 'smooth'
      });
    }
  }, []);

  // Update visible page range when current page changes
  useEffect(() => {
    if (!numPages) return;

    const start = Math.max(1, currentPage - PAGE_BUFFER);
    const end = Math.min(numPages, currentPage + PAGE_BUFFER);

    setVisiblePageRange({ start, end });
  }, [currentPage, numPages, PAGE_BUFFER]);

  // Track current visible page with Intersection Observer (optimized)
  useEffect(() => {
    if (!pdfContainerRef.current || !numPages) return;

    let debounceTimer: ReturnType<typeof setTimeout>;

    const observerOptions = {
      root: pdfContainerRef.current,
      rootMargin: '-40% 0px -40% 0px', // Trigger when page is near center
      threshold: 0.1 // Require at least 10% visibility
    };

    const observerCallback = (entries: IntersectionObserverEntry[]) => {
      // Debounce to avoid excessive updates during fast scrolling
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        entries.forEach(entry => {
          if (entry.isIntersecting) {
            const pageNum = parseInt(entry.target.getAttribute('data-page-number') || '1');
            setCurrentPage(pageNum);
          }
        });
      }, 100); // 100ms debounce
    };

    const observer = new IntersectionObserver(observerCallback, observerOptions);

    // Observe all page containers (including placeholders)
    pageRefs.current.forEach((pageElement) => {
      observer.observe(pageElement);
    });

    return () => {
      clearTimeout(debounceTimer);
      observer.disconnect();
    };
  }, [numPages]);

  // Mindmap state
  const [mindmapData, setMindmapData] = useState<MindmapNode[]>([]);
  const [summaries, setSummaries] = useState<MindmapSummary[]>([]);
  const [arrows, setArrows] = useState<MindmapArrow[]>([]);
  const [selectedNode, setSelectedNode] = useState<MindmapNode | null>(null);
  const [hasCoordinates, setHasCoordinates] = useState(false);
  const [mindmapCollapsed, setMindmapCollapsed] = useState(false);
  const [mindmapLoading, setMindmapLoading] = useState(false);
  const [mindmapError, setMindmapError] = useState<string | null>(null);
  const mindmapWrapperRef = useRef<HTMLDivElement | null>(null);
  const [mindmapViewportWidth, setMindmapViewportWidth] = useState<number>(1200);
  const [mindmapViewportHeight, setMindmapViewportHeight] = useState<number>(600);
  const initialCollapseAppliedRef = useRef(false);

  // New mindmap state management
  const {
    collapsedNodes,
    zoomLevel,
    setCollapsedNodes,
    setZoom,
    zoomIn: zoomInMindmap,
    zoomOut: zoomOutMindmap,
    resetZoom: resetZoomMindmap,
  } = useMindmapState();

  const [reactFlowInstance, setReactFlowInstance] = useState<ReactFlowInstance | null>(null);

  useEffect(() => {
    initialCollapseAppliedRef.current = false;
    setCollapsedNodes(new Set());
  }, [id, setCollapsedNodes]);

  useEffect(() => {
    if (initialCollapseAppliedRef.current || mindmapData.length === 0) {
      return;
    }

    const defaultCollapsed = new Set<string>();
    mindmapData.forEach(node => {
      const level = node.level ?? 1;
      if (level >= 2) {
        defaultCollapsed.add(node.node_id || node.id);
      }
    });

    setCollapsedNodes(defaultCollapsed);
    initialCollapseAppliedRef.current = true;
  }, [mindmapData, setCollapsedNodes]);

  // Collapse all and expand all functions
  const collapseAllNodes = useCallback(() => {
    const collapseTargets = new Set<string>();
    mindmapData.forEach(node => {
      collapseTargets.add(node.node_id || node.id);
    });
    setCollapsedNodes(collapseTargets);
  }, [mindmapData, setCollapsedNodes]);

  const expandAllNodes = useCallback(() => {
    setCollapsedNodes(new Set());
  }, [setCollapsedNodes]);

  const handleNodeToggle = useCallback((nodeId: string) => {
    setCollapsedNodes(prev => {
      const next = new Set(prev);
      if (next.has(nodeId)) {
        next.delete(nodeId);
      } else {
        next.add(nodeId);
      }
      return next;
    });
  }, [setCollapsedNodes]);

  // Convert mindmap data to React Flow format (initial empty state)
  const initialNodes: Node[] = [];
  const initialEdges: Edge[] = [];

  const [nodes, setNodes] = useState<Node[]>(initialNodes);
  const [edges, setEdges] = useState<Edge[]>(initialEdges);

  // Chat state
  const [sessions, setSessions] = useState<any[]>([]);
  const [sessionsLoading, setSessionsLoading] = useState(true);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
  const [chatMessages, setChatMessages] = useState<any[]>([]);
  const [chatCollapsed, setChatCollapsed] = useState(false);
  const [chatMode, setChatMode] = useState<'qa' | 'idea'>('qa');
  const [question, setQuestion] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [sessionsCollapsed, setSessionsCollapsed] = useState(false);
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState('');
  const chatContainerRef = useRef<HTMLDivElement>(null);

  // Idea generation task state
  const [ideaTaskId, setIdeaTaskId] = useState<string | null>(null);
  const [ideaTaskStatus, setIdeaTaskStatus] = useState<any>(null);
  const [ideaPolling, setIdeaPolling] = useState(false);
  const [ideaPollingInterval, setIdeaPollingInterval] = useState(2000);
  const ideaPollingTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Summary state
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryActiveStyle, setSummaryActiveStyle] = useState<'blog' | 'beginner' | 'professional' | null>(null);

  // Highlight state
  const [highlightBoxes, setHighlightBoxes] = useState<HighlightBox[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  // Generate highlight boxes from mindmap data when it loads
  useEffect(() => {
    if (!mindmapData || mindmapData.length === 0) {
      setHighlightBoxes([]);
      setHasCoordinates(false);
      return;
    }

    const boxes = mindmapData.flatMap(node => {
      const nodeId = node.node_id || node.id;
      const fallbackPage = Number(node.page_number);
      const parsedBoxes = extractBoundingBoxes(
        node.bounding_box,
        Number.isFinite(fallbackPage) ? fallbackPage : undefined
      );

      if (parsedBoxes.length === 0) {
        return [];
      }

      return parsedBoxes
        .map(({ page, bbox }) => {
          const resolvedPage = Number(
            page ?? (Number.isFinite(fallbackPage) ? fallbackPage : undefined)
          );
          if (!Number.isFinite(resolvedPage)) {
            return null;
          }
          return {
            nodeId,
            page: resolvedPage,
            bbox,
          };
        })
        .filter((entry): entry is HighlightBox => entry !== null);
    });

    setHighlightBoxes(boxes);
    setHasCoordinates(boxes.length > 0);
  }, [mindmapData]);


  // Update React Flow nodes and edges when mindmap data or collapse state changes
  useEffect(() => {
    if (mindmapData.length === 0) {
      setNodes([]);
      setEdges([]);
      return;
    }

    const visibleMindmapNodes = getVisibleNodes(mindmapData, collapsedNodes);
    if (visibleMindmapNodes.length === 0) {
      setNodes([]);
      setEdges([]);
      return;
    }

    const nodesWithPositions = calculateNodePositions(visibleMindmapNodes, mindmapViewportWidth);
    const visibleNodeIds = new Set(nodesWithPositions.map(n => n.node_id || n.id));

    const newNodes: Node[] = nodesWithPositions.map(node => {
      const nodeId = node.node_id || node.id;
      const hasChildren = mindmapData.some(n => n.parent_node_id === node.id || n.parent_node_id === node.node_id);

      return {
        id: nodeId,
        type: 'custom',
        position: node.position,
        selected: selectedNodeId === nodeId, // Explicitly set selected state
        data: {
          title: node.title,
          summary: node.summary || '',
          tags: node.tags || [],
          level: node.level || 1,
          id: nodeId,
          hasChildren,
          isCollapsed: collapsedNodes.has(nodeId),
          onCollapse: () => handleNodeToggle(nodeId),
          onClick: () => {
            // Handle click within custom node
            const mindmapNode = mindmapData.find(n => n.node_id === nodeId || n.id === nodeId);
            if (mindmapNode) {
              // Toggle selection
              if (selectedNodeId === nodeId) {
                setSelectedNode(null);
                setSelectedNodeId(null);
              } else {
                setSelectedNode(mindmapNode);
                setSelectedNodeId(nodeId);

                // Auto-navigate to PDF page if the node has a page number
                if (mindmapNode.page_number && numPages) {
                  const targetPage = Math.max(1, Math.min(mindmapNode.page_number, numPages));
                  scrollToPage(targetPage);
                }
              }
            }
          },
        },
      };
    });

    const allEdges: Edge[] = [];
    const edgeSet = new Set<string>();

    visibleMindmapNodes.forEach(node => {
      if (!node.parent_node_id) {
        return;
      }
      const parentNode = mindmapData.find(n => n.id === node.parent_node_id);
      if (!parentNode) {
        return;
      }

      const childNodeId = node.node_id || node.id;
      const parentNodeId = parentNode.node_id || parentNode.id;
      if (!visibleNodeIds.has(parentNodeId) || !visibleNodeIds.has(childNodeId)) {
        return;
      }

      const edgeKey = `${parentNodeId}-${childNodeId}`;
      if (edgeSet.has(edgeKey)) {
        return;
      }

      allEdges.push({
        id: `hierarchy-${edgeKey}`,
        source: parentNodeId,
        target: childNodeId,
        type: 'smoothstep',
        animated: false,
        style: {
          stroke: '#52525B',
          strokeWidth: 2,
          strokeLinecap: 'round',
        },
      });
      edgeSet.add(edgeKey);
    });

    arrows.forEach(arrow => {
      const edgeKey = `${arrow.from_node_id}-${arrow.to_node_id}`;
      if (edgeSet.has(edgeKey)) {
        return;
      }

      const sourceNode = mindmapData.find(n => (n.node_id || n.id) === arrow.from_node_id);
      const targetNode = mindmapData.find(n => (n.node_id || n.id) === arrow.to_node_id);

      if (
        sourceNode &&
        targetNode &&
        visibleNodeIds.has(sourceNode.node_id || sourceNode.id) &&
        visibleNodeIds.has(targetNode.node_id || targetNode.id)
      ) {
        allEdges.push({
          id: `arrow-${arrow.arrow_id || arrow.id}`,
          source: arrow.from_node_id,
          target: arrow.to_node_id,
          label: arrow.label || undefined,
          type: 'smoothstep',
          animated: !!arrow.label,
          style: {
            stroke: arrow.label ? '#f59e0b' : '#52525B',
            strokeWidth: 2,
            strokeDasharray: arrow.label ? undefined : '6 3',
            strokeLinecap: 'round',
          },
        });
        edgeSet.add(edgeKey);
      }
    });

    setNodes(newNodes);
    setEdges(allEdges);
  }, [mindmapData, arrows, collapsedNodes, handleNodeToggle, mindmapViewportWidth, selectedNodeId, setSelectedNode, setSelectedNodeId, numPages, setCurrentPage]);

  const fitMindmapToView = useCallback(
    (delay = 0) => {
      if (!reactFlowInstance) {
        return;
      }

      const nodeCount = reactFlowInstance.getNodes().length;
      if (nodeCount === 0) {
        return;
      }

      const performFit = () => {
        // Use ReactFlow's built-in fitView method for optimal centering and scaling
        reactFlowInstance.fitView({
          padding: 0.1, // 10% padding around the content
          duration: 400, // Smooth animation
          maxZoom: 2.5,
          minZoom: 0.2,
        });

        // Update our zoom state to match the new viewport
        const viewport = reactFlowInstance.getViewport();
        setZoom(viewport.zoom);
      };

      if (delay > 0) {
        setTimeout(performFit, delay);
      } else {
        requestAnimationFrame(performFit);
      }
    },
    [reactFlowInstance, setZoom]
  );

  // Re-fit view when chat or mindmap panel is collapsed/expanded
  useEffect(() => {
    if (!mindmapCollapsed) {
      fitMindmapToView(350);
    }
  }, [chatCollapsed, mindmapCollapsed, fitMindmapToView]);

  // Monitor container size changes with ResizeObserver
  useEffect(() => {
    if (!mindmapWrapperRef.current) {
      return;
    }

    const element = mindmapWrapperRef.current;

    const updateViewportSize = () => {
      const rect = element.getBoundingClientRect();
      if (!rect.width || !rect.height) {
        return;
      }
      setMindmapViewportWidth(rect.width);
      setMindmapViewportHeight(rect.height);
    };

    updateViewportSize();

    let timeoutId: ReturnType<typeof setTimeout>;
    const resizeObserver = new ResizeObserver(() => {
      updateViewportSize();
      clearTimeout(timeoutId);
      timeoutId = setTimeout(() => fitMindmapToView(), 100);
    });

    resizeObserver.observe(element);

    return () => {
      clearTimeout(timeoutId);
      resizeObserver.disconnect();
    };
  }, [fitMindmapToView]);

  // Apply zoom level changes triggered from MindmapControls
  // Only update viewport when zoomLevel is changed by our controls (not by ReactFlow Controls)
  useEffect(() => {
    if (!reactFlowInstance) {
      return;
    }
    const currentViewport = reactFlowInstance.getViewport();
    // Only update if there's a significant difference (to avoid conflicts with ReactFlow Controls)
    if (Math.abs(currentViewport.zoom - zoomLevel) > 0.01) {
      reactFlowInstance.setViewport(
        { ...currentViewport, zoom: zoomLevel },
        { duration: 200 }
      );
    }
  }, [zoomLevel, reactFlowInstance]);

  const handleReactFlowInit = useCallback((instance: ReactFlowInstance) => {
    setReactFlowInstance(instance);
    fitMindmapToView(100);
  }, [fitMindmapToView]);

  const handleViewportChange = useCallback((_: any, viewport: Viewport) => {
    if (viewport && typeof viewport.zoom === 'number') {
      // Update our zoom state to match ReactFlow's internal state
      setZoom(viewport.zoom);
    }
  }, [setZoom]);

  // Auto-scroll chat
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [chatMessages]);

  const loadPaper = useCallback(async () => {
    if (!id) return;
    try {
      const paper = await paperAPI.get(id);
      setPaper(paper);
      setPdfUrl(paper.effective_pdf_url || null);
      setPdfSourceType(paper.pdf_source_type || null);
      setPdfProxyFallbackUsed(false);
    } catch (error) {
      console.error('Error loading paper:', error);
    } finally {
      setLoading(false);
    }
  }, [id]);

  const loadMindmapData = useCallback(async () => {
    if (!id) return;
    setMindmapLoading(true);
    setMindmapError(null);
    try {
      const nodesData = await mindmapAPI.getNodes(id);
      const summariesResult = await mindmapAPI.getSummaries(id);
      const arrowsResult = await mindmapAPI.getArrows(id);

      setMindmapData(nodesData || []);
      setSummaries(summariesResult || []);
      setArrows(arrowsResult || []);
    } catch (error) {
      console.error('Error loading mindmap data:', error);
      setMindmapData([]);
      setSummaries([]);
      setArrows([]);
      setMindmapError('加载思维导图失败，请稍后重试');
      toast.error('加载思维导图失败，请稍后重试。');
    } finally {
      setMindmapLoading(false);
    }
  }, [id]);

  // Handle node click
  const onNodeClick = useCallback((event: React.MouseEvent, node: Node) => {
    const mindmapNode = mindmapData.find(n => n.node_id === node.id || n.id === node.id);
    if (mindmapNode) {
      const nodeId = mindmapNode.node_id || mindmapNode.id;

      // Toggle selection: if already selected, unselect; otherwise select
      if (selectedNodeId === nodeId) {
        setSelectedNode(null);
        setSelectedNodeId(null);
      } else {
        setSelectedNode(mindmapNode);
        setSelectedNodeId(nodeId);

        // Auto-navigate to PDF page if the node has a page number
        if (mindmapNode.page_number && numPages) {
          const targetPage = Math.max(1, Math.min(mindmapNode.page_number, numPages));
          scrollToPage(targetPage);
        }
      }
    }
  }, [mindmapData, numPages, selectedNodeId, scrollToPage]);

  // Load paper data
  useEffect(() => {
    if (id) {
      loadPaper();
    }
  }, [id, loadPaper]);

  // Load mindmap data
  useEffect(() => {
    if (id) {
      loadMindmapData();
    }
  }, [id, loadMindmapData]);

  // Load sessions
  const loadSessions = useCallback(async () => {
    if (!id) return;
    try {
      setSessionsLoading(true);
      // Load sessions from FastAPI
      const sessionsData = await sessionAPI.list(id, chatMode);
      setSessions(sessionsData || []);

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
      // Load chat history from FastAPI
      const result = await chatAPI.getHistory(sessionId);
      setChatMessages(result.data || []);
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

  // Idea task polling effect
  useEffect(() => {
    if (ideaTaskId && ideaPolling) {
      const timeoutId = setTimeout(() => {
        pollIdeaTaskStatus();
      }, ideaPollingInterval);

      ideaPollingTimeoutRef.current = timeoutId;

      return () => {
        if (ideaPollingTimeoutRef.current) {
          clearTimeout(ideaPollingTimeoutRef.current);
        }
      };
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ideaTaskId, ideaPolling, ideaPollingInterval]);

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
      // Create session using FastAPI
      const session = await sessionAPI.create({
        paper_id: id!,
        conversation_type: chatMode,
        title: 'New Session...'
      });

      if (session) {
        setSessions(prevSessions => [session, ...prevSessions]);
        setCurrentSessionId(session.id);
        setChatMessages([]);
        return session;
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
      // Delete session using FastAPI
      await sessionAPI.delete(sessionId);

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
      // Update session title using FastAPI
      await sessionAPI.update(editingSessionId, { title: editingTitle });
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

    const currentQuestion = question;
    setQuestion('');

    // Handle idea generation mode differently
    if (chatMode === 'idea') {
      setChatLoading(true);
      const userMessage = { role: 'user', content: currentQuestion };
      setChatMessages(prev => [...prev, userMessage, { role: 'assistant', content: '🔄 正在提交想法生成任务...' }]);

      try {
        // Submit task to Idea API
        const response = await ideaAPI.generate({
          paper_id: id!,
          constraints: currentQuestion,
        });

        setIdeaTaskId(response.task_id);
        setIdeaPolling(true);
        setIdeaPollingInterval(2000);

        setChatMessages(prev => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage && lastMessage.role === 'assistant') {
            return [...prev.slice(0, -1), { ...lastMessage, content: `✅ 任务已提交 (ID: ${response.task_id})\n🔄 正在生成研究想法...` }];
          }
          return prev;
        });

      } catch (error) {
        console.error('Error generating ideas:', error);
        setChatMessages(prev => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage && lastMessage.role === 'assistant') {
            return [...prev.slice(0, -1), { ...lastMessage, content: `❌ 错误: ${error instanceof Error ? error.message : '提交任务失败'}` }];
          }
          return prev;
        });
      } finally {
        setChatLoading(false);
      }
      return;
    }

    // Normal QA mode
    let sessionId = currentSessionId;
    let isFirstMessage = false;

    setChatLoading(true);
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

      // Send message using FastAPI with streaming
      const responseStream = await chatAPI.sendMessage({
        paper_id: id!,
        node_id: selectedNode?.node_id || undefined,
        question: currentQuestion,
        session_id: sessionId || undefined,
        conversation_type: chatMode,
        context: selectedNode?.content || '',
        generate_title: isFirstMessage,
      });

      const reader = responseStream.getReader();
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
        // Reload sessions to get updated title
        await loadSessions();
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

  // Idea task polling logic
  const pollIdeaTaskStatus = async () => {
    if (!ideaTaskId) return;

    try {
      const status = await ideaAPI.getTaskStatus(ideaTaskId);
      setIdeaTaskStatus(status);

      // Update chat messages with progress
      setChatMessages(prev => {
        const lastMessage = prev[prev.length - 1];
        if (lastMessage && lastMessage.role === 'assistant') {
          let content = `✅ 任务已提交 (ID: ${ideaTaskId})\n`;

          if (status.status === 'pending') {
            content += '⏳ 等待处理...';
          } else if (status.status === 'running') {
            content += '🔄 正在生成研究想法...\n';
            if (status.current_progress) {
              content += `📊 ${status.current_progress}`;
            }
          } else if (status.status === 'completed' && status.current_ideas) {
            content = `✅ 生成完成！\n\n${status.current_ideas}`;
          } else if (status.status === 'failed') {
            content = `❌ 生成失败\n${status.message || '未知错误'}`;
          } else if (status.status === 'awaiting_feedback') {
            content += '💬 等待反馈...\n';
            if (status.current_ideas) {
              content += `\n当前想法：\n${status.current_ideas}`;
            }
          }

          return [...prev.slice(0, -1), { ...lastMessage, content }];
        }
        return prev;
      });

      // Stop polling if completed or failed
      if (status.status === 'completed' || status.status === 'failed') {
        setIdeaPolling(false);
        if (ideaPollingTimeoutRef.current) {
          clearTimeout(ideaPollingTimeoutRef.current);
        }
        return;
      }

      // Pause polling if awaiting_feedback
      if (status.status === 'awaiting_feedback') {
        setIdeaPolling(false);
        return;
      }

      // Calculate next interval with exponential backoff
      const nextInterval = calculateIdeaPollingInterval();
      setIdeaPollingInterval(nextInterval);

    } catch (error) {
      console.error('Error polling idea task status:', error);
      setIdeaPolling(false);
    }
  };

  const calculateIdeaPollingInterval = (): number => {
    if (ideaPollingInterval < 8000) {
      return ideaPollingInterval * 2;
    } else if (ideaPollingInterval === 8000) {
      return 10000;
    } else if (ideaPollingInterval === 10000) {
      return 15000;
    } else if (ideaPollingInterval === 15000) {
      return 20000;
    } else {
      return 30000;
    }
  };

  // Handle summary generation with SSE streaming
  const handleSummarize = async (style: 'blog' | 'beginner' | 'professional') => {
    if (summaryLoading) return;

    setSummaryLoading(true);
    setSummaryActiveStyle(style);

    // Extract content based on scope
    let textToSummarize = '';
    const extractNodeContent = (nodeId: string, visited: Set<string> = new Set()): string => {
      if (visited.has(nodeId)) return '';
      visited.add(nodeId);

      const node = mindmapData.find(n => (n.node_id || n.id) === nodeId);
      if (!node) return '';

      let content = node.content || node.summary || '';

      // Get children content recursively
      const children = mindmapData.filter(n => n.parent_node_id === nodeId);
      for (const child of children) {
        content += ' ' + extractNodeContent(child.node_id || child.id, visited);
      }

      return content;
    };

    if (selectedNodeId) {
      // Summarize selected node and its children
      textToSummarize = extractNodeContent(selectedNodeId);
    } else {
      // Summarize full paper - concatenate all mindmap nodes
      textToSummarize = mindmapData
        .map(node => node.content || node.summary || '')
        .filter(content => content.length > 0)
        .join(' ');
    }

    // Add user message indicating summary request
    const scopeText = selectedNodeId ? '当前选中内容' : '全文';
    const styleText = style === 'blog' ? '博客风格' : style === 'beginner' ? '小白风格' : '专业风格';
    const userMessage = {
      role: 'user',
      content: `请用${styleText}总结${scopeText}`
    };
    setChatMessages(prev => [...prev, userMessage, { role: 'assistant', content: '' }]);

    try {
      // Create SSE connection
      const userId = getOrCreateUserId();
      const response = await fetch('/api/v1/summary', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Cookie': `userId=${userId}`
        },
        credentials: 'include',
        body: JSON.stringify({
          text: textToSummarize,
          style: style,
          node_id: selectedNodeId,
          paper_id: id
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      if (!response.body) {
        throw new Error('Response body is null');
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let currentEvent = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          // Parse event type
          if (line.startsWith('event: ')) {
            currentEvent = line.slice(7).trim();
          }
          // Parse data based on current event type
          else if (line.startsWith('data: ')) {
            const data = line.slice(6);
            try {
              const parsed = JSON.parse(data);

              if (currentEvent === 'status') {
                // Status updates (optional: show in UI)
                console.log('📌 Status:', parsed.message);
              } else if (currentEvent === 'chunk') {
                // Update assistant message with new chunk
                setChatMessages(prev => {
                  const lastMessage = prev[prev.length - 1];
                  if (lastMessage && lastMessage.role === 'assistant') {
                    const updatedMessage = {
                      ...lastMessage,
                      content: lastMessage.content + (parsed.text || '')
                    };
                    return [...prev.slice(0, -1), updatedMessage];
                  }
                  return prev;
                });
              } else if (currentEvent === 'complete') {
                console.log('✅ Summary complete:', parsed.metadata);
                // Optionally update with full summary if needed
                if (parsed.summary) {
                  setChatMessages(prev => {
                    const lastMessage = prev[prev.length - 1];
                    if (lastMessage && lastMessage.role === 'assistant') {
                      // Only update if content is incomplete
                      if (!lastMessage.content || lastMessage.content.length < parsed.summary.length) {
                        const updatedMessage = {
                          ...lastMessage,
                          content: parsed.summary
                        };
                        return [...prev.slice(0, -1), updatedMessage];
                      }
                    }
                    return prev;
                  });
                }
              } else if (currentEvent === 'error') {
                throw new Error(parsed.message || 'Summary generation failed');
              }
            } catch (e) {
              if (e instanceof Error && e.message.includes('Summary generation failed')) {
                throw e;
              }
              console.warn('Failed to parse SSE data:', data, e);
            }
          }
        }
      }

    } catch (error) {
      console.error('Error generating summary:', error);
      setChatMessages(prev => {
        const lastMessage = prev[prev.length - 1];
        if (lastMessage && lastMessage.role === 'assistant') {
          const updatedMessage = {
            ...lastMessage,
            content: `生成摘要时出错: ${error instanceof Error ? error.message : '未知错误'}`
          };
          return [...prev.slice(0, -1), updatedMessage];
        }
        return prev;
      });
    } finally {
      setSummaryLoading(false);
      setSummaryActiveStyle(null);
    }
  };

  // Helper function to get userId
  function getOrCreateUserId(): string {
    const cookies = document.cookie.split(';');
    for (const cookie of cookies) {
      const [name, value] = cookie.trim().split('=');
      if (name === 'userId') {
        return decodeURIComponent(value);
      }
    }
    return '0000000'; // Development default
  }

  if (loading) {
    return (
      <div className="h-screen bg-dark-base flex items-center justify-center">
        <div className="flex items-center gap-3">
          <Loader2 className="w-5 h-5 text-accent-blue animate-spin" />
          <span className="text-sm text-zinc-500">加载中...</span>
        </div>
      </div>
    );
  }

  if (!paper) {
    return (
      <div className="h-screen bg-dark-base flex items-center justify-center">
        <div className="text-center">
          <p className="text-sm text-zinc-400">未找到论文</p>
          <button
            onClick={() => navigate(-1)}
            className="mt-4 px-4 py-2 bg-dark-elevated hover:bg-dark-hover text-zinc-300 rounded-lg text-sm transition-colors"
          >
            返回
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen bg-dark-base flex flex-col">
      {/* Navigation bar */}
      <div className="bg-dark-surface/80 backdrop-blur-xl border-b border-dark-border-subtle px-6 py-3 flex items-center gap-4 shrink-0">
        <button
          onClick={() => navigate(-1)}
          className="p-2 -ml-2 text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover rounded-lg transition-all duration-200"
        >
          <ArrowLeft className="w-5 h-5" />
        </button>
        <div className="flex-1 min-w-0">
          <h1 className="text-sm font-semibold text-zinc-100 line-clamp-1">
            {paper.title}
          </h1>
          <div className="text-xs text-zinc-500">
            {paper.authors?.slice(0, 3).map((a: any) => a.name).join(', ')}
          </div>
        </div>
        <div className="flex items-center gap-3">
          {hasCoordinates && (
            <div className="flex items-center gap-1.5 px-2.5 py-1 bg-emerald-500/10 border border-emerald-500/20 rounded-lg">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
              <span className="text-xs text-emerald-400 font-medium">已关联</span>
            </div>
          )}
          {mindmapData.some(n => n.tags && n.tags.length > 0) && (
            <div className="flex items-center gap-1.5 px-2.5 py-1 bg-accent-purple/10 border border-accent-purple/20 rounded-lg">
              <div className="w-1.5 h-1.5 rounded-full bg-accent-purple" />
              <span className="text-xs text-purple-400 font-medium">LLM增强</span>
            </div>
          )}
        </div>
      </div>

      {/* Main content area: Left PDF (50%) + Right Panel (50%) */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left: PDF viewer */}
        <div className="w-1/2 border-r border-dark-border-subtle flex flex-col bg-dark-base">
          {/* PDF controls */}
          <div className="bg-dark-surface border-b border-dark-border-subtle px-4 py-2 flex items-center justify-between shrink-0">
            <div className="flex items-center gap-3">
              <button
                onClick={() => scrollToPage(Math.max(1, currentPage - 1))}
                disabled={currentPage <= 1}
                className="p-1.5 hover:bg-dark-hover rounded-lg disabled:opacity-30 transition-colors"
                title="上一页"
              >
                <ChevronLeft className="w-4 h-4 text-zinc-400" />
              </button>
              <span className="text-xs text-zinc-400 font-medium tabular-nums">
                {currentPage} / {numPages || '?'}
              </span>
              <button
                onClick={() => scrollToPage(Math.min(numPages || 1, currentPage + 1))}
                disabled={currentPage >= (numPages || 1)}
                className="p-1.5 hover:bg-dark-hover rounded-lg disabled:opacity-30 transition-colors"
                title="下一页"
              >
                <ChevronRight className="w-4 h-4 text-zinc-400" />
              </button>
            </div>

            <div className="flex items-center gap-2">
              <button onClick={zoomOut} className="p-1.5 hover:bg-dark-hover rounded-lg transition-colors">
                <ZoomOut className="w-4 h-4 text-zinc-400" />
              </button>
              <span className="text-xs text-zinc-500 font-medium tabular-nums w-12 text-center">
                {Math.round(scale * 100)}%
              </span>
              <button onClick={zoomIn} className="p-1.5 hover:bg-dark-hover rounded-lg transition-colors">
                <ZoomIn className="w-4 h-4 text-zinc-400" />
              </button>
            </div>
          </div>

          {/* PDF render area */}
          <div
            ref={pdfContainerRef}
            className="flex-1 overflow-auto p-4 flex flex-col items-center bg-dark-elevated/50"
            onMouseEnter={() => setIsMouseOverPDF(true)}
            onMouseLeave={() => setIsMouseOverPDF(false)}
          >
            {pdfUrl ? (
              pdfLoading ? (
                <div className="flex-1 flex items-center justify-center">
                  <div className="flex flex-col items-center gap-4 w-72">
                    <Loader2 className="w-6 h-6 text-accent-blue animate-spin" />
                    <div className="w-full">
                      <div className="flex justify-between text-xs text-zinc-500 mb-2">
                        <span>{pdfLoadingStatus}</span>
                        <span>{pdfLoadingProgress}%</span>
                      </div>
                      <div className="w-full h-2 bg-dark-base rounded-full overflow-hidden">
                        <div
                          className="h-full bg-accent-blue rounded-full transition-all duration-300 ease-out"
                          style={{ width: `${pdfLoadingProgress}%` }}
                        />
                      </div>
                    </div>
                  </div>
                </div>
              ) : pdfError ? (
                <div className="flex-1 flex items-center justify-center">
                  <div className="text-sm text-red-400">{pdfError}</div>
                </div>
              ) : pdfSource ? (
                <Document
                  file={pdfSource}
                  onLoadProgress={onDocumentLoadProgress}
                  onLoadSuccess={onDocumentLoadSuccess}
                  loading={
                    <div className="flex-1 flex items-center justify-center min-h-[400px]">
                      <div className="flex flex-col items-center gap-4 w-72">
                        <Loader2 className="w-6 h-6 text-accent-blue animate-spin" />
                        <div className="w-full">
                          <div className="flex justify-between text-xs text-zinc-500 mb-2">
                            <span>{pdfLoadingStatus}</span>
                            <span>{pdfLoadingProgress}%</span>
                          </div>
                          <div className="w-full h-2 bg-dark-base rounded-full overflow-hidden">
                            <div
                              className="h-full bg-accent-blue rounded-full transition-all duration-300 ease-out"
                              style={{ width: `${pdfLoadingProgress}%` }}
                            />
                          </div>
                        </div>
                      </div>
                    </div>
                  }
                  error={<div className="text-sm text-red-400">PDF渲染失败</div>}
                >
                  <div className="space-y-4">
                    {numPages && Array.from({ length: numPages }, (_, index) => index + 1).map((pageNum) => {
                      // Only render pages within visible range for performance
                      const shouldRender = pageNum >= visiblePageRange.start && pageNum <= visiblePageRange.end;

                      return (
                        <div
                          key={pageNum}
                          ref={(el) => {
                            if (el) {
                              pageRefs.current.set(pageNum, el);
                            } else {
                              pageRefs.current.delete(pageNum);
                            }
                          }}
                          data-page-number={pageNum}
                          className="relative"
                          style={{
                            // Use min-height for placeholder to prevent layout shift
                            minHeight: shouldRender ? 'auto' : `${1100 * scale}px`
                          }}
                        >
                          {shouldRender ? (
                            <>
                              <Page
                                pageNumber={pageNum}
                                scale={scale}
                                renderTextLayer={true}
                                renderAnnotationLayer={true}
                              />

                              {/* Highlight overlay for this page */}
                              {hasCoordinates && highlightBoxes
                                .filter(box => box.page === pageNum && box.nodeId === selectedNodeId)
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
                                        backgroundColor: 'rgba(59, 130, 246, 0.2)',
                                        border: '2px solid #3B82F6',
                                        cursor: 'pointer',
                                        pointerEvents: 'auto',
                                        transition: 'all 0.2s ease',
                                        zIndex: 10,
                                      }}
                                      className="hover:bg-accent-blue/30"
                                      title="点击跳转到思维导图节点"
                                    />
                                  );
                                })}

                              {/* Page number indicator */}
                              <div className="absolute top-2 right-2 bg-dark-surface/80 backdrop-blur-sm text-zinc-400 px-2 py-1 rounded-lg text-xs border border-dark-border-subtle">
                                {pageNum}
                              </div>
                            </>
                          ) : (
                            /* Placeholder for unrendered pages */
                            <div
                              className="flex items-center justify-center bg-dark-elevated border border-dark-border-subtle rounded-lg"
                              style={{ height: `${1100 * scale}px` }}
                            >
                              <div className="text-zinc-600 text-sm">
                                第 {pageNum} 页
                              </div>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </Document>
              ) : null
            ) : (
              <div className="flex-1 flex items-center justify-center">
                <div className="text-center">
                  <p className="text-sm text-zinc-400 mb-2">PDF 文件不可用</p>
                  <p className="text-xs text-zinc-600">
                    请从论文详情页面解析 PDF 以启用关联阅读。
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
            className={`border-b border-dark-border-subtle relative transition-all duration-300 min-h-0 ${
              mindmapCollapsed ? 'h-12 flex-none' : 'flex-1'
            }`}
          >
            {/* Mindmap title bar */}
            <div className="absolute top-0 left-0 right-0 bg-dark-surface border-b border-dark-border-subtle px-4 py-2 flex items-center justify-between z-10">
              <div className="flex items-center gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-accent-purple" />
                <h3 className="text-xs font-semibold text-zinc-300">论文思维导图</h3>
              </div>
              <button
                onClick={() => setMindmapCollapsed(!mindmapCollapsed)}
                className="p-1.5 hover:bg-dark-hover rounded-lg transition-colors"
                title={mindmapCollapsed ? '展开思维导图' : '折叠思维导图'}
              >
                {mindmapCollapsed ? (
                  <ChevronDown className="w-4 h-4 text-zinc-500" />
                ) : (
                  <ChevronUp className="w-4 h-4 text-zinc-500" />
                )}
              </button>
            </div>

            {/* Mindmap content */}
            <div
              className={`pt-12 h-full ${
                mindmapCollapsed ? 'hidden' : 'block'
              }`}
            >
              {mindmapData.length > 0 ? (
                <div className="relative w-full h-full" ref={mindmapWrapperRef}>
                  <MindmapControls
                    zoomLevel={zoomLevel}
                    onZoomIn={zoomInMindmap}
                    onZoomOut={zoomOutMindmap}
                    onReset={resetZoomMindmap}
                    onCollapseAll={collapseAllNodes}
                    onExpandAll={expandAllNodes}
                  />
                  <ReactFlow
                    nodes={nodes}
                    edges={edges}
                    nodeTypes={nodeTypes}
                    nodeDragThreshold={999999}
                    nodesDraggable={false}
                    onNodeClick={onNodeClick}
                    onInit={handleReactFlowInit}
                    onMove={handleViewportChange}
                    minZoom={0.2}
                    maxZoom={2.5}
                    defaultEdgeOptions={{
                      type: 'smoothstep',
                      animated: false,
                      style: { stroke: '#52525B', strokeWidth: 2, strokeLinecap: 'round' },
                    }}
                    className="bg-dark-base"
                  >
                    <Controls showZoom={true} showFitView={true} showInteractive={false} />
                    <Background color="#27272A" gap={20} />
                  </ReactFlow>
                </div>
              ) : (
                <div className="h-full flex flex-col items-center justify-center gap-3 text-center px-4">
                  {mindmapLoading ? (
                    <>
                      <Loader2 className="w-5 h-5 text-accent-blue animate-spin" />
                      <p className="text-xs text-zinc-500">正在加载思维导图...</p>
                    </>
                  ) : mindmapError ? (
                    <>
                      <p className="text-xs text-zinc-400">{mindmapError}</p>
                      <button
                        onClick={() => loadMindmapData()}
                        className="px-3 py-1.5 text-xs rounded-lg bg-accent-blue hover:bg-accent-blue/90 text-white transition-colors"
                      >
                        重新加载
                      </button>
                    </>
                  ) : (
                    <p className="text-xs text-zinc-600">暂无思维导图数据</p>
                  )}
                </div>
              )}

              {/* Summary nodes display */}
              {summaries.length > 0 && selectedNode && (
                <div className="absolute bottom-4 left-4 right-4 bg-accent-purple/10 border border-accent-purple/30 rounded-xl p-3 max-h-32 overflow-y-auto backdrop-blur-sm">
                  <div className="text-xs font-semibold text-purple-400 mb-1">相关摘要</div>
                  {summaries
                    .filter(s => s.child_node_ids.includes(selectedNode.node_id || selectedNode.id))
                    .map((summary, idx) => (
                      <div key={idx} className="text-xs text-zinc-300 mb-1">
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
            <div className={`bg-dark-surface flex flex-col border-r border-dark-border-subtle transition-all duration-300 ${
              sessionsCollapsed ? 'w-auto' : 'w-64'
            }`}>
              {/* Sessions header with + and collapse buttons */}
              <div className="px-3 py-2 border-b border-dark-border-subtle">
                <div className="flex items-center justify-between">
                  <span className={`text-xs font-medium text-zinc-400 ${sessionsCollapsed ? 'hidden' : ''}`}>
                    会话历史
                  </span>
                  <div className={`flex items-center ${sessionsCollapsed ? 'w-full justify-center' : 'gap-1'}`}>
                    <button
                      onClick={createNewSession}
                      className={`w-7 h-7 rounded-lg bg-dark-elevated hover:bg-dark-hover items-center justify-center transition-colors ${sessionsCollapsed ? 'hidden' : 'flex'}`}
                      title="新建会话"
                    >
                      <Plus className="w-4 h-4 text-zinc-500" />
                    </button>
                    <button
                      onClick={() => setSessionsCollapsed(!sessionsCollapsed)}
                      className="w-7 h-7 rounded-lg bg-dark-elevated hover:bg-dark-hover flex items-center justify-center transition-colors"
                      title={sessionsCollapsed ? '展开会话' : '折叠会话'}
                    >
                      {sessionsCollapsed ? (
                        <PanelLeftOpen className="w-4 h-4 text-zinc-500" />
                      ) : (
                        <PanelLeftClose className="w-4 h-4 text-zinc-500" />
                      )}
                    </button>
                  </div>
                </div>
              </div>

              {/* Sessions list */}
              <div className={`flex-1 overflow-y-auto ${sessionsCollapsed ? 'hidden' : 'block'}`}>
                {sessionsLoading ? (
                  <div className="p-4 text-center">
                    <Loader2 className="w-4 h-4 text-accent-blue animate-spin mx-auto" />
                  </div>
                ) : !Array.isArray(sessions) || sessions.length === 0 ? (
                  <div className="p-4 text-center text-xs text-zinc-600">
                    暂无会话
                  </div>
                ) : (
                  <div className="space-y-1 p-2">
                    {sessions.map((session) => (
                      <div
                        key={session.id}
                        className={`group relative p-3 rounded-lg cursor-pointer transition-all duration-200 ${
                          currentSessionId === session.id
                            ? 'bg-accent-blue/10 border border-accent-blue/30'
                            : 'hover:bg-dark-hover border border-transparent'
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
                            className="w-full px-2 py-1 bg-dark-elevated border border-accent-blue/50 rounded-lg text-xs text-zinc-200 focus:outline-none focus:ring-2 focus:ring-accent-blue/50"
                            autoFocus
                          />
                        ) : (
                          <>
                            <p className="text-xs font-medium text-zinc-300 line-clamp-2 pr-6">
                              {session.title}
                            </p>
                            <p className="text-[10px] text-zinc-600 mt-1">
                              {new Date(session.updated_at).toLocaleDateString('zh-CN')}
                            </p>
                            <div className="absolute top-2 right-2 flex items-center opacity-0 group-hover:opacity-100 transition-opacity">
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleRenameStart(session);
                                }}
                                className="p-1 hover:bg-dark-elevated rounded-lg"
                                title="重命名会话"
                              >
                                <Pencil className="w-3 h-3 text-zinc-500" />
                              </button>
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  deleteSession(session.id);
                                }}
                                className="p-1 hover:bg-red-500/10 rounded-lg"
                                title="删除会话"
                              >
                                <Trash2 className="w-3 h-3 text-red-400" />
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
            <div className="flex-1 bg-dark-base flex flex-col">
              {/* Chat header */}
              <div className="border-b border-dark-border-subtle px-4 py-3 shrink-0">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    {/* Mode toggle */}
                    <div className="flex items-center gap-1 mb-2">
                      <button
                        onClick={() => setChatMode('qa')}
                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-200 ${
                          chatMode === 'qa'
                            ? 'bg-accent-blue text-white'
                            : 'text-zinc-500 hover:bg-dark-hover hover:text-zinc-300'
                        }`}
                      >
                        <MessageCircle className="w-3.5 h-3.5" />
                        <span>问答</span>
                      </button>
                      <button
                        onClick={() => setChatMode('idea')}
                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-200 ${
                          chatMode === 'idea'
                            ? 'bg-accent-purple text-white'
                            : 'text-zinc-500 hover:bg-dark-hover hover:text-zinc-300'
                        }`}
                      >
                        <Lightbulb className="w-3.5 h-3.5" />
                        <span>生成想法</span>
                      </button>
                    </div>

                    {selectedNode && (
                      <div className="mt-1">
                        <p className="text-xs text-zinc-500 line-clamp-2">
                          {selectedNode.summary}
                        </p>
                        {selectedNode.tags && selectedNode.tags.length > 0 && (
                          <div className="flex gap-1 mt-1">
                            {selectedNode.tags.map((tag, idx) => (
                              <span key={idx} className={`tag tag-${tag} px-2 py-0.5 rounded-full text-[10px]`}>
                                {tag}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      onClick={() => setChatCollapsed(!chatCollapsed)}
                      className="p-1.5 hover:bg-dark-hover rounded-lg transition-colors"
                      title={chatCollapsed ? '展开对话' : '折叠对话'}
                    >
                      {chatCollapsed ? (
                        <ChevronUp className="w-4 h-4 text-zinc-500" />
                      ) : (
                        <ChevronDown className="w-4 h-4 text-zinc-500" />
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
                    <p className="text-xs text-zinc-600">
                      {chatMode === 'qa'
                        ? (selectedNode ? '询问此章节内容' : '询问整篇论文')
                        : (selectedNode ? '基于此节点生成想法' : '与AI协作生成想法')}
                    </p>
                  </div>
                ) : (
                  chatMessages.map((msg, idx) => (
                    <div
                      key={idx}
                      className={`flex items-start gap-3 ${
                        msg.role === 'user' ? 'flex-row-reverse' : ''
                      }`}
                    >
                      <div
                        className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 ${
                          msg.role === 'assistant'
                            ? 'bg-accent-purple/20 text-accent-purple'
                            : 'bg-dark-elevated text-zinc-400'
                        }`}
                      >
                        {msg.role === 'assistant' ? (
                          <Bot className="w-4 h-4" />
                        ) : (
                          <User className="w-4 h-4" />
                        )}
                      </div>
                      <div
                        className={`p-3 rounded-xl max-w-[85%] ${
                          msg.role === 'user'
                            ? 'bg-accent-blue text-white rounded-br-sm'
                            : 'bg-dark-elevated text-zinc-200 rounded-bl-sm border border-dark-border-subtle'
                        }`}
                      >
                        {msg.role === 'assistant' && msg.content === '' && chatLoading && idx === chatMessages.length - 1 ? (
                          <div className="flex items-center gap-1.5 py-1">
                            <span className="w-1.5 h-1.5 bg-zinc-500 rounded-full animate-pulse" style={{ animationDelay: '0s' }}></span>
                            <span className="w-1.5 h-1.5 bg-zinc-500 rounded-full animate-pulse" style={{ animationDelay: '0.2s' }}></span>
                            <span className="w-1.5 h-1.5 bg-zinc-500 rounded-full animate-pulse" style={{ animationDelay: '0.4s' }}></span>
                          </div>
                        ) : (
                          <p className="text-xs whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>

              {/* Summary Buttons */}
              {chatMode === 'qa' && !chatCollapsed && (
                <SummaryButtons
                  onSummarize={handleSummarize}
                  disabled={chatLoading || summaryLoading}
                  loading={summaryLoading}
                  activeStyle={summaryActiveStyle}
                  photonCost={getCost('summary')}
                />
              )}

              {/* Input box */}
              <div className={`border-t border-dark-border-subtle p-4 shrink-0 ${
                chatCollapsed ? 'hidden' : 'block'
              }`}>
                <form onSubmit={handleAskQuestion} className="flex gap-2">
                  <input
                    type="text"
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder={
                      chatMode === 'qa'
                        ? (selectedNode ? "询问此章节内容..." : "询问整篇论文...")
                        : (selectedNode ? "基于此概念生成想法..." : "生成创新想法...")
                    }
                    className="flex-1 px-4 py-2.5 bg-dark-elevated border border-dark-border-subtle rounded-xl text-sm text-zinc-200 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-accent-blue/50 focus:border-accent-blue/50 transition-all duration-200"
                  />
                  <button
                    type="submit"
                    disabled={chatLoading || !question.trim()}
                    className={`flex items-center justify-center gap-1.5 px-4 py-2.5 text-white rounded-xl text-xs font-medium disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 ${
                      chatMode === 'qa'
                        ? 'bg-accent-blue hover:bg-accent-blue/90'
                        : 'bg-accent-purple hover:bg-accent-purple/90'
                    }`}
                  >
                    {chatLoading ? '思考中...' : (chatMode === 'qa' ? '发送' : '生成')}
                    {getCost(chatMode === 'qa' ? 'chat' : 'idea_generate') && (
                      <PhotonBadge cost={getCost(chatMode === 'qa' ? 'chat' : 'idea_generate')!} />
                    )}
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
