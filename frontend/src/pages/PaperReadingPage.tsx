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
  RefreshCw,
  Send,
  X,
  MapPin,
  FileText,
  GripHorizontal,
  HelpCircle,
} from 'lucide-react';
import { useTourContext } from '../components/tour';
import { paperReadingTourConfig } from '../components/tour/tourSteps';
import { toast } from 'sonner';

import { paperAPI, mindmapAPI, sessionAPI, chatAPI, ideaAPI, noteAPI, API_BASE_URL } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import type { MindmapNode, MindmapSummary, MindmapArrow, NodeNote } from '../lib/api';
import { PhotonBadge } from '../components/PhotonBadge';
import { usePaymentConfig } from '../hooks/usePaymentConfig';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { PdfAnnotation, processAnnotationsForPage, AnnotationData, getLevelPalette } from '../components/PdfAnnotation';
import { shouldUseProxy, isLocalUrl, isAbsoluteHttpUrl } from '../lib/pdfCorsConfig';

// Import Node Components
import 'reactflow/dist/style.css';
import 'react-pdf/dist/Page/TextLayer.css';
import 'react-pdf/dist/Page/AnnotationLayer.css';

// Set up PDF.js worker - use version from react-pdf's bundled pdfjs to avoid version mismatch
pdfjs.GlobalWorkerOptions.workerSrc = `//unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.mjs`;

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

// 环境变量读取助手：控制流式输出节奏
const getEnvNumber = (value: any, fallback: number, min: number, max: number): number => {
  const n = Number(value);
  if (Number.isFinite(n) && n >= min && n <= max) return n;
  return fallback;
};

// 可通过 .env 设置：
// VITE_CHAT_STREAM_INTERVAL_MS 控制刷新间隔（默认 80ms）
// VITE_CHAT_STREAM_CHARS_PER_TICK 控制每次输出字符数（默认 12，作为基准速度）
const STREAM_FLUSH_INTERVAL = getEnvNumber(import.meta.env.VITE_CHAT_STREAM_INTERVAL_MS, 80, 16, 200);

// 自适应缓冲配置
// VITE_STREAM_BUFFER_START: 开始输出的最小缓冲量（默认 30 字符）
// VITE_STREAM_BUFFER_LOW: 低水位阈值，触发减速（默认 50 字符）
// VITE_STREAM_BUFFER_HIGH: 高水位阈值，触发加速（默认 200 字符）
// VITE_STREAM_MIN_CHARS: 最小输出速度（默认 4 字符/tick）
// VITE_STREAM_BASE_CHARS: 基准输出速度（默认 12 字符/tick）
// VITE_STREAM_MAX_CHARS: 最大输出速度（默认 24 字符/tick）
// VITE_STREAM_SMOOTHING: 速率平滑系数（默认 0.3）
const BUFFER_START_THRESHOLD = getEnvNumber(import.meta.env.VITE_STREAM_BUFFER_START, 30, 10, 100);
const BUFFER_LOW_THRESHOLD = getEnvNumber(import.meta.env.VITE_STREAM_BUFFER_LOW, 50, 20, 100);
const BUFFER_HIGH_THRESHOLD = getEnvNumber(import.meta.env.VITE_STREAM_BUFFER_HIGH, 200, 100, 500);
const MIN_CHARS_PER_TICK = getEnvNumber(import.meta.env.VITE_STREAM_MIN_CHARS, 4, 1, 10);
const BASE_CHARS_PER_TICK = getEnvNumber(import.meta.env.VITE_STREAM_BASE_CHARS, 12, 4, 20);
const MAX_CHARS_PER_TICK = getEnvNumber(import.meta.env.VITE_STREAM_MAX_CHARS, 24, 15, 50);
const RATE_SMOOTHING_FACTOR = getEnvNumber(import.meta.env.VITE_STREAM_SMOOTHING, 0.3, 0.1, 0.8);

// 保留旧常量以兼容（映射到新的基准速度）
const STREAM_CHARS_PER_TICK = getEnvNumber(import.meta.env.VITE_CHAT_STREAM_CHARS_PER_TICK, BASE_CHARS_PER_TICK, 4, 200);

/**
 * 计算自适应输出速率
 * 根据缓冲区水位动态调整输出速度，实现视觉上的匀速效果
 */
const calculateOutputRate = (bufferLength: number, streamDone: boolean): number => {
  // 流结束时，以基准速率输出剩余内容
  if (streamDone) {
    return BASE_CHARS_PER_TICK;
  }

  // 等待阶段：缓冲区未达到启动阈值时不输出
  if (bufferLength < BUFFER_START_THRESHOLD) {
    return 0;
  }

  // 低水位：减速（线性插值到最小速度）
  if (bufferLength < BUFFER_LOW_THRESHOLD) {
    const ratio = (bufferLength - BUFFER_START_THRESHOLD) / (BUFFER_LOW_THRESHOLD - BUFFER_START_THRESHOLD);
    return MIN_CHARS_PER_TICK + (BASE_CHARS_PER_TICK - MIN_CHARS_PER_TICK) * ratio;
  }

  // 高水位：加速（线性插值到最大速度，超出100字符后封顶）
  if (bufferLength > BUFFER_HIGH_THRESHOLD) {
    const excess = bufferLength - BUFFER_HIGH_THRESHOLD;
    const speedup = Math.min(excess / 100, 1);
    return BASE_CHARS_PER_TICK + (MAX_CHARS_PER_TICK - BASE_CHARS_PER_TICK) * speedup;
  }

  // 正常范围：基准速率
  return BASE_CHARS_PER_TICK;
};

/**
 * 平滑速率变化，避免突变
 * 使用指数移动平均实现渐进式调整
 */
const createRateSmoother = () => {
  let smoothedRate = BASE_CHARS_PER_TICK;
  return (targetRate: number): number => {
    smoothedRate = smoothedRate + RATE_SMOOTHING_FACTOR * (targetRate - smoothedRate);
    return Math.max(1, Math.round(smoothedRate));
  };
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

// === 想法生成阶段类型和辅助函数（组件外部定义以避免依赖问题）===
interface IdeaProgressEntry {
  timestamp: number;
  status: string;
  progress: string;
  ideas?: string;
}

type StageId = 'init' | 'literature' | 'generation' | 'refinement' | 'complete';

interface ProgressStage {
  id: StageId;
  name: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'awaiting_feedback';
  messages: IdeaProgressEntry[];
  startTime?: number;
  endTime?: number;
}

// 阶段配置
const STAGE_CONFIG: Record<StageId, { name: string; order: number }> = {
  init: { name: '初始化', order: 0 },
  literature: { name: '文献调研', order: 1 },
  generation: { name: '想法生成', order: 2 },
  refinement: { name: '想法优化', order: 3 },
  complete: { name: '完成', order: 4 },
};

// 阶段关键词映射（用于解析进度消息）
const STAGE_KEYWORDS: Record<StageId, string[]> = {
  init: ['任务已提交', '开始处理', 'Task submitted', '约束条件', 'pending', '初始化'],
  literature: ['文献', 'literature', '调研', '搜索相关论文', 'gathering', 'scholar', '论文检索'],
  generation: ['生成想法', '分析', 'generating', 'idea', '研究方向', '创新点', 'brainstorm'],
  refinement: ['优化', '反馈', 'refinement', 'feedback', 'refin', '迭代', '改进'],
  complete: ['完成', 'completed', '生成完成', '最终', 'final'],
};

// 进度消息中文翻译映射
const PROGRESS_TRANSLATIONS: Record<string, string> = {
  'Starting literature gathering': '正在收集相关文献...',
  'Generating initial ideas': '正在生成初步想法...',
  'Refining ideas based on feedback': '根据反馈优化想法中...',
  'Literature gathering completed': '文献调研完成',
  'Idea generation in progress': '想法生成中...',
  'Awaiting user feedback': '等待用户反馈...',
  'Processing feedback': '正在处理反馈...',
  'Finalizing ideas': '正在完善想法...',
};

// 解析进度消息归属阶段
const parseProgressToStage = (progress: string): StageId => {
  const lowerProgress = progress.toLowerCase();
  for (const [stageId, keywords] of Object.entries(STAGE_KEYWORDS) as [StageId, string[]][]) {
    if (keywords.some(kw => lowerProgress.includes(kw.toLowerCase()))) {
      return stageId;
    }
  }
  return 'generation'; // 默认归类到"想法生成"阶段
};

// 翻译进度消息
const translateProgress = (progress: string): string => {
  // 先尝试精确匹配
  if (PROGRESS_TRANSLATIONS[progress]) {
    return PROGRESS_TRANSLATIONS[progress];
  }
  // 再尝试部分匹配
  for (const [en, zh] of Object.entries(PROGRESS_TRANSLATIONS)) {
    if (progress.toLowerCase().includes(en.toLowerCase())) {
      return progress.replace(new RegExp(en, 'i'), zh);
    }
  }
  return progress;
};

// 将进度历史按阶段分组
const groupProgressByStages = (history: IdeaProgressEntry[]): ProgressStage[] => {
  const stagesMap: Record<StageId, ProgressStage> = {
    init: { id: 'init', name: STAGE_CONFIG.init.name, status: 'pending', messages: [] },
    literature: { id: 'literature', name: STAGE_CONFIG.literature.name, status: 'pending', messages: [] },
    generation: { id: 'generation', name: STAGE_CONFIG.generation.name, status: 'pending', messages: [] },
    refinement: { id: 'refinement', name: STAGE_CONFIG.refinement.name, status: 'pending', messages: [] },
    complete: { id: 'complete', name: STAGE_CONFIG.complete.name, status: 'pending', messages: [] },
  };

  let currentStageId: StageId = 'init';

  history.forEach(entry => {
    const stageId = parseProgressToStage(entry.progress);
    currentStageId = stageId;
    stagesMap[stageId].messages.push(entry);

    // 更新阶段时间
    if (!stagesMap[stageId].startTime) {
      stagesMap[stageId].startTime = entry.timestamp;
    }
    stagesMap[stageId].endTime = entry.timestamp;

    // 根据消息状态更新阶段状态
    if (entry.status === 'completed' && stageId === 'complete') {
      stagesMap[stageId].status = 'completed';
    } else if (entry.status === 'failed' || entry.status === 'error') {
      stagesMap[stageId].status = 'failed';
    } else if (entry.status === 'awaiting_feedback') {
      stagesMap[stageId].status = 'awaiting_feedback';
    } else if (entry.status === 'running' || stagesMap[stageId].messages.length > 0) {
      stagesMap[stageId].status = 'running';
    }
  });

  // 设置已完成阶段的状态
  const stageOrder: StageId[] = ['init', 'literature', 'generation', 'refinement', 'complete'];
  let reachedCurrent = false;
  for (const stageId of stageOrder) {
    if (stagesMap[stageId].messages.length > 0) {
      if (!reachedCurrent && stageId !== currentStageId) {
        stagesMap[stageId].status = 'completed';
      }
      reachedCurrent = stageId === currentStageId;
    }
  }

  return stageOrder.map(id => stagesMap[id]);
};

// 计算整体进度百分比
const calculateOverallProgress = (stages: ProgressStage[]): number => {
  const completedStages = stages.filter(s => s.status === 'completed').length;
  const runningStages = stages.filter(s => s.status === 'running' || s.status === 'awaiting_feedback').length;
  const totalStages = stages.length;
  return Math.round(((completedStages + runningStages * 0.5) / totalStages) * 100);
};

// 获取当前活动阶段
const getCurrentStage = (stages: ProgressStage[]): ProgressStage | null => {
  return stages.find(s => s.status === 'running' || s.status === 'awaiting_feedback') || null;
};

export default function PaperReadingPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { getCost } = usePaymentConfig();
  const { startTour, hasCompletedTour } = useTourContext();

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

  // Fetch PDF with CORS blocklist optimization and streaming support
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

      // 使用CORS黑名单决定是否直接使用代理
      const useProxyDirectly = !isAbsoluteHttpUrl(pdfUrl) ||
                               isLocalUrl(pdfUrl) ||
                               shouldUseProxy(pdfUrl) ||
                               pdfProxyFallbackUsed ||
                               pdfSourceType === 'local';

      setPdfLoading(true);
      setPdfError(null);
      setPdfLoadingProgress(0);
      setPdfLoadingStatus(useProxyDirectly ? '正在通过代理加载...' : '正在连接PDF源...');

      try {
        let fetchUrl = pdfUrl;
        let isProxyMode = useProxyDirectly;

        // 如果使用代理模式，优先使用流式端点
        if (isProxyMode && id) {
          fetchUrl = `${API_BASE_URL}/papers/${id}/pdf/stream`;
        }

        const fetchOptions: RequestInit = {
          credentials: 'include',
        };

        const response = await fetch(fetchUrl, fetchOptions);

        // If remote fetch fails (CORS/redirect) and we haven't tried proxy, switch to proxy
        if (!isProxyMode && (!response.ok || response.type === 'opaqueredirect')) {
          if (id) {
            setPdfLoadingStatus('连接受限，切换代理加载...');
            setPdfProxyFallbackUsed(true);
            // 使用流式端点
            fetchUrl = `${API_BASE_URL}/papers/${id}/pdf/stream`;
            isProxyMode = true;
            // 重新发起请求
            const proxyResponse = await fetch(fetchUrl, { credentials: 'include' });
            if (!proxyResponse.ok) {
              throw new Error(`HTTP ${proxyResponse.status}`);
            }
            await processResponse(proxyResponse);
            return;
          }
        }

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        await processResponse(response);

        async function processResponse(resp: Response) {
          const contentLength = resp.headers.get('Content-Length');
          const totalSize = contentLength ? parseInt(contentLength, 10) : 0;

          if (!resp.body) {
            throw new Error('Response body is null');
          }

          setPdfLoadingStatus('正在下载PDF数据...');
          setPdfLoadingProgress(5);

          const reader = resp.body.getReader();
          const chunks: Uint8Array[] = [];
          let receivedLength = 0;

          while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            if (cancelled) return;

            chunks.push(value);
            receivedLength += value.length;

            if (totalSize > 0) {
              const progress = Math.min(Math.round((receivedLength / totalSize) * 90), 90);
              setPdfLoadingProgress(progress);
              const sizeMB = (receivedLength / 1024 / 1024).toFixed(1);
              const totalMB = (totalSize / 1024 / 1024).toFixed(1);
              setPdfLoadingStatus(`正在下载... ${sizeMB}MB / ${totalMB}MB`);
            } else {
              const sizeMB = (receivedLength / 1024 / 1024).toFixed(1);
              setPdfLoadingStatus(`正在下载... 已接收 ${sizeMB}MB`);
              const estimatedProgress = Math.min(Math.round((receivedLength / (5 * 1024 * 1024)) * 70), 70);
              setPdfLoadingProgress(Math.max(10, estimatedProgress));
            }
          }

          if (cancelled) return;

          setPdfLoadingStatus('正在处理PDF数据...');
          setPdfLoadingProgress(92);

          const allChunks = new Uint8Array(receivedLength);
          let position = 0;
          for (const chunk of chunks) {
            allChunks.set(chunk, position);
            position += chunk.length;
          }

          // 直接创建Blob（流式端点返回二进制，无需Base64解码）
          const blob = new Blob([allChunks.buffer], { type: 'application/pdf' });
          blobUrl = URL.createObjectURL(blob);
          setPdfBlobUrl(blobUrl);
          setPdfError(null);
          setPdfLoadingStatus('正在解析PDF...');
          setPdfLoadingProgress(50);
        }
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to load PDF:', error);
          // 如果直接下载失败，尝试代理
          if (!pdfProxyFallbackUsed && id && isAbsoluteHttpUrl(pdfUrl)) {
            setPdfLoadingStatus('连接受限，切换代理加载...');
            setPdfProxyFallbackUsed(true);
            return; // 会触发useEffect重新执行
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
    const initialEnd = Math.min(numPages, 1 + PAGE_BUFFER);
    setVisiblePageRange({ start: 1, end: initialEnd });
    setPdfLoadingProgress(100);
    setPdfLoadingStatus('加载完成');
  };

  // PDF document load error handler
  const onDocumentLoadError = (error: Error) => {
    console.error('PDF Document load error:', error);
    setPdfError(`PDF渲染失败: ${error.message}`);
    setPdfLoading(false);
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
  const [nodeNotes, setNodeNotes] = useState<NodeNote[]>([]);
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
  const sessionInitRef = useRef(false);

  // Idea generation task state
  const [ideaTaskId, setIdeaTaskId] = useState<string | null>(null);
  const [ideaTaskStatus, setIdeaTaskStatus] = useState<any>(null);
  const [ideaPolling, setIdeaPolling] = useState(false);
  const [ideaPollingInterval, setIdeaPollingInterval] = useState(2000);
  const ideaPollingTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const ideaPollingActiveRef = useRef(false);
  const ideaProgressKeyRef = useRef<string | null>(null);
  const ideaErrorCountRef = useRef(0);

  // Idea progress history state
  const [ideaProgressHistory, setIdeaProgressHistory] = useState<IdeaProgressEntry[]>([]);
  const [currentIdeas, setCurrentIdeas] = useState<string | null>(null);
  const [awaitingFeedback, setAwaitingFeedback] = useState(false);
  const [feedbackInput, setFeedbackInput] = useState('');
  const [feedbackLoading, setFeedbackLoading] = useState(false);

  // 阶段卡片折叠状态
  const [collapsedStages, setCollapsedStages] = useState<Set<StageId>>(new Set());

  // 当等待反馈时，自动展开refinement阶段
  useEffect(() => {
    if (awaitingFeedback) {
      setCollapsedStages(prev => {
        if (prev.has('refinement')) {
          const next = new Set(prev);
          next.delete('refinement');
          return next;
        }
        return prev;
      });
    }
  }, [awaitingFeedback]);

  // 切换阶段折叠状态
  const toggleStageCollapse = (stageId: StageId) => {
    setCollapsedStages(prev => {
      const next = new Set(prev);
      if (next.has(stageId)) {
        next.delete(stageId);
      } else {
        next.add(stageId);
      }
      return next;
    });
  };

  // 计算分组后的阶段（使用 useMemo 优化）
  const progressStages = useMemo(() => groupProgressByStages(ideaProgressHistory), [ideaProgressHistory]);
  const overallProgress = useMemo(() => calculateOverallProgress(progressStages), [progressStages]);
  const currentStage = useMemo(() => getCurrentStage(progressStages), [progressStages]);

  // Summary state
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryActiveStyle, setSummaryActiveStyle] = useState<'blog' | 'beginner' | 'professional' | null>(null);
  const [sessionSummarizing, setSessionSummarizing] = useState(false);  // 会话总结进行中

  // Highlight state
  const [highlightBoxes, setHighlightBoxes] = useState<HighlightBox[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [expandedAnnotationId, setExpandedAnnotationId] = useState<string | null>(null);

  // Notes panel state
  const [expandedNoteIds, setExpandedNoteIds] = useState<Set<string>>(new Set());
  const [notesPanelHeight, setNotesPanelHeight] = useState(200); // Default height in pixels
  const notesPanelRef = useRef<HTMLDivElement>(null);
  const isDraggingPanel = useRef(false);

  // Extract node content recursively (reusable for both summary and chat)
  const extractNodeContent = useCallback((nodeId: string, visited: Set<string> = new Set()): string => {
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
  }, [mindmapData]);

  // Clear selected node context
  const clearSelectedNodeContext = useCallback(() => {
    setSelectedNode(null);
    setSelectedNodeId(null);
    setExpandedAnnotationId(null);
  }, []);

  // Get display name for selected node
  const getNodeDisplayName = useCallback((node: MindmapNode | null): string => {
    if (!node) return '';
    return node.title || node.summary?.substring(0, 30) || '选中节点';
  }, []);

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

  // Auto-start tour for first-time users
  useEffect(() => {
    if (!loading && paper && mindmapData.length > 0 && !hasCompletedTour('paper-reading')) {
      // Delay to ensure DOM is ready
      const timer = setTimeout(() => {
        startTour(paperReadingTourConfig);
      }, 800);
      return () => clearTimeout(timer);
    }
  }, [loading, paper, mindmapData.length, hasCompletedTour, startTour]);

  // Manual tour trigger
  const handleStartTour = useCallback(() => {
    startTour(paperReadingTourConfig);
  }, [startTour]);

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
                setExpandedAnnotationId(null);
              } else {
                setSelectedNode(mindmapNode);
                setSelectedNodeId(nodeId);
                setExpandedAnnotationId(nodeId);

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
      const notesResult = await noteAPI.getPaperNotes(id);

      setMindmapData(nodesData || []);
      setSummaries(summariesResult || []);
      setArrows(arrowsResult || []);
      setNodeNotes(notesResult || []);
    } catch (error) {
      console.error('Error loading mindmap data:', error);
      setMindmapData([]);
      setSummaries([]);
      setArrows([]);
      setNodeNotes([]);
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
        setExpandedAnnotationId(null); // Collapse annotation when deselecting
      } else {
        setSelectedNode(mindmapNode);
        setSelectedNodeId(nodeId);
        setExpandedAnnotationId(nodeId); // Expand corresponding annotation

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
  // Create new session (default title)
  const createNewSession = useCallback(async (title = 'New Session...'): Promise<any | null> => {
    try {
      if (!id) return null;
      const session = await sessionAPI.create({
        paper_id: id,
        conversation_type: chatMode,
        title,
      });

      if (session) {
        setSessions(prev => [session, ...prev]);
        setCurrentSessionId(session.id);
        setChatMessages([]);
        return session;
      }
      return null;
    } catch (error) {
      console.error('Error creating session:', error);
      return null;
    }
  }, [id, chatMode]);

  const loadSessions = useCallback(async () => {
    if (!id) return;
    try {
      setSessionsLoading(true);
      // Load sessions from FastAPI
      const sessionsData = await sessionAPI.list(id, chatMode);
      setSessions(sessionsData || []);

      // Auto-select first session or create one if none exist
      if (sessionsData && sessionsData.length > 0) {
        setCurrentSessionId(prev => prev || sessionsData[0].id);
        sessionInitRef.current = true;
      } else if (!sessionInitRef.current) {
        const newSession = await createNewSession();
        if (newSession) {
          sessionInitRef.current = true;
        }
      }

    } catch (error) {
      console.error('Error loading sessions:', error);
      setSessions([]);
    } finally {
      setSessionsLoading(false);
    }
  }, [id, chatMode, createNewSession]);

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

  // Keep a ref of polling activity to avoid stale closures
  useEffect(() => {
    ideaPollingActiveRef.current = ideaPolling;
  }, [ideaPolling]);

  // Idea task polling effect (self-scheduling even if interval doesn't change)
  useEffect(() => {
    if (!ideaTaskId || !ideaPolling) return;

    const run = async () => {
      await pollIdeaTaskStatus();

      // schedule next poll if still active
      if (ideaPollingActiveRef.current) {
        if (ideaPollingTimeoutRef.current) {
          clearTimeout(ideaPollingTimeoutRef.current);
        }
        ideaPollingTimeoutRef.current = setTimeout(run, ideaPollingInterval);
      }
    };

    // kick off first poll
    ideaPollingTimeoutRef.current = setTimeout(run, ideaPollingInterval);

    return () => {
      if (ideaPollingTimeoutRef.current) {
        clearTimeout(ideaPollingTimeoutRef.current);
      }
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ideaTaskId, ideaPolling, ideaPollingInterval]);

  // Expand all parent nodes to make a node visible
  const expandParentNodes = useCallback((nodeId: string) => {
    const parentEffectiveIds: string[] = [];
    let currentNode = mindmapData.find(n => (n.node_id || n.id) === nodeId);

    while (currentNode?.parent_node_id) {
      // Find the parent node
      const parentNode = mindmapData.find(n => n.id === currentNode?.parent_node_id);
      if (parentNode) {
        // Use the effective ID format (node_id || id) that collapsedNodes uses
        const parentEffectiveId = parentNode.node_id || parentNode.id;
        parentEffectiveIds.push(parentEffectiveId);
        currentNode = parentNode;
      } else {
        break;
      }
    }

    if (parentEffectiveIds.length > 0) {
      setCollapsedNodes(prev => {
        const next = new Set(prev);
        parentEffectiveIds.forEach(id => next.delete(id));
        return next;
      });
    }
  }, [mindmapData, setCollapsedNodes]);

  // Scroll mindmap to center on a specific node (with retry for newly expanded nodes)
  const scrollMindmapToNode = useCallback((nodeId: string, retryCount = 0) => {
    if (!reactFlowInstance) return;

    const flowNode = reactFlowInstance.getNode(nodeId);
    if (flowNode) {
      // Get current viewport zoom to preserve it
      const currentViewport = reactFlowInstance.getViewport();
      // Center on the node with animation, keeping current zoom
      reactFlowInstance.setCenter(
        flowNode.position.x + 140, // Offset for node width (~280/2)
        flowNode.position.y + 50,  // Offset for node height
        { duration: 400, zoom: currentViewport.zoom }
      );
    } else if (retryCount < 5) {
      // Node not found yet (might be waiting for React Flow to update after expanding parents)
      // Retry with increasing delay
      setTimeout(() => scrollMindmapToNode(nodeId, retryCount + 1), 100 * (retryCount + 1));
    }
  }, [reactFlowInstance]);

  // Handle highlight click - select node and scroll mindmap to it
  const handleHighlightClick = useCallback((nodeId: string) => {
    const node = mindmapData.find(n => n.node_id === nodeId || n.id === nodeId);
    if (node) {
      const effectiveNodeId = node.node_id || node.id;
      setSelectedNode(node);
      setSelectedNodeId(effectiveNodeId);
      setExpandedAnnotationId(effectiveNodeId); // Also expand annotation

      // Expand parent nodes first, then scroll to the node
      expandParentNodes(effectiveNodeId);
      // Small delay to allow React Flow to update after expanding parents
      setTimeout(() => scrollMindmapToNode(effectiveNodeId), 100);
    }
  }, [mindmapData, expandParentNodes, scrollMindmapToNode]);

  // Handle annotation toggle - expand/collapse annotation and trigger mindmap selection
  const handleAnnotationToggle = useCallback((nodeId: string) => {
    if (expandedAnnotationId === nodeId) {
      // Collapse if already expanded
      setExpandedAnnotationId(null);
    } else {
      // Expand and select in mindmap
      setExpandedAnnotationId(nodeId);
      handleHighlightClick(nodeId);
    }
  }, [expandedAnnotationId, handleHighlightClick]);

  // Toggle note expansion
  const toggleNoteExpansion = useCallback((noteId: string) => {
    setExpandedNoteIds(prev => {
      const next = new Set(prev);
      if (next.has(noteId)) {
        next.delete(noteId);
      } else {
        next.add(noteId);
      }
      return next;
    });
  }, []);

  // Handle notes panel resize
  const handlePanelResizeStart = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    isDraggingPanel.current = true;
    const startY = e.clientY;
    const startHeight = notesPanelHeight;

    const handleMouseMove = (e: MouseEvent) => {
      if (!isDraggingPanel.current) return;
      const delta = startY - e.clientY;
      const newHeight = Math.max(100, Math.min(window.innerHeight * 0.6, startHeight + delta));
      setNotesPanelHeight(newHeight);
    };

    const handleMouseUp = () => {
      isDraggingPanel.current = false;
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
    };

    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);
  }, [notesPanelHeight]);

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

  // 总结当前Session的辅助函数
  const summarizeCurrentSession = async (): Promise<void> => {
    if (!currentSessionId || chatMessages.length < 2) return;

    setSessionSummarizing(true);
    const toastId = toast.loading('正在总结会话...');

    try {
      console.log('[Session] Summarizing current session:', currentSessionId);
      const result = await chatAPI.summarizeSession(currentSessionId);

      if (result.success && !result.skipped && result.note) {
        const note = result.note;
        const newNote: NodeNote = {
          id: note.id,
          paper_id: id!,
          node_id: note.node_id,
          note_text: note.note_text,
          note_type: note.note_type as 'note' | 'summary' | 'qa' | 'session_summary',
          created_at: note.created_at || new Date().toISOString(),
          updated_at: note.updated_at || new Date().toISOString()
        };

        // 检查是否已存在该笔记（根据note id）
        setNodeNotes(prev => {
          const existingIndex = prev.findIndex(n => n.id === note.id);
          if (existingIndex >= 0) {
            // 更新现有笔记
            const updated = [...prev];
            updated[existingIndex] = newNote;
            console.log('[Session] Summary updated successfully');
            return updated;
          } else {
            // 添加新笔记到最前面
            console.log('[Session] Summary created successfully');
            return [newNote, ...prev];
          }
        });
        toast.success('会话总结已保存', { id: toastId });
      } else if (result.skipped) {
        console.log('[Session] Summary skipped:', result.message);
        toast.dismiss(toastId);
      }
    } catch (error: any) {
      // 总结失败不阻断后续操作，显示错误提示
      const errorMsg = error?.response?.data?.detail || error?.message || '未知错误';
      console.error('[Session] Failed to summarize session:', errorMsg, error);
      toast.error(`会话总结失败: ${errorMsg}`, { id: toastId });
    } finally {
      setSessionSummarizing(false);
    }
  };

  // 切换Session时自动总结当前Session
  const handleSessionSwitch = async (newSessionId: string) => {
    if (newSessionId === currentSessionId || sessionSummarizing) return;

    // 先总结当前Session
    await summarizeCurrentSession();

    // 切换到新Session
    setCurrentSessionId(newSessionId);
  };

  // 创建新Session时先总结当前Session
  const handleCreateNewSession = async () => {
    if (sessionSummarizing) return;

    // 先总结当前Session
    await summarizeCurrentSession();

    // 创建新Session
    await createNewSession();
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

      // Reset all idea-related state for new task
      setIdeaProgressHistory([]);
      setCurrentIdeas(null);
      setAwaitingFeedback(false);
      setFeedbackInput('');
      ideaProgressKeyRef.current = null;

      // Add initial progress entry
      setIdeaProgressHistory([{
        timestamp: Date.now(),
        status: 'pending',
        progress: `📝 约束条件: ${currentQuestion || '无'}`
      }]);

      try {
        // Submit task to Idea API
      const response = await ideaAPI.generate({
        paper_id: id!,
        constraints: currentQuestion,
      });

        setIdeaTaskId(response.task_id);
        setIdeaPolling(true);
        ideaPollingActiveRef.current = true;
        setIdeaPollingInterval(2000);

        // Add task submitted to history
        setIdeaProgressHistory(prev => [...prev, {
          timestamp: Date.now(),
          status: 'running',
          progress: `✅ 任务已提交 (ID: ${response.task_id})`
        }]);

        toast.success('想法生成任务已提交');

      } catch (error) {
        console.error('Error generating ideas:', error);
        // Add error to history
        setIdeaProgressHistory(prev => [...prev, {
          timestamp: Date.now(),
          status: 'error',
          progress: `❌ 提交失败: ${error instanceof Error ? error.message : '未知错误'}`
        }]);
        toast.error(`提交任务失败: ${error instanceof Error ? error.message : '未知错误'}`);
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
      // Use extractNodeContent for consistent context with quick summary
      // When no node selected, use full paper content as context
      const contextContent = selectedNodeId
        ? extractNodeContent(selectedNodeId)
        : mindmapData
            .map(node => node.content || node.summary || '')
            .filter(content => content.length > 0)
            .join(' ');
      const responseStream = await chatAPI.sendMessage({
        paper_id: id!,
        node_id: selectedNode?.id || undefined,  // Use primary key 'id', not 'node_id'
        question: currentQuestion,
        session_id: sessionId || undefined,
        conversation_type: chatMode,
        context: contextContent,
        generate_title: isFirstMessage,
      });

      const reader = responseStream.getReader();
      const decoder = new TextDecoder();
      let assistantContent = '';
      let bufferedText = '';
      let streamDone = false;
      let outputStarted = false;
      const getSmoothedRate = createRateSmoother();
      let flushTimer: ReturnType<typeof setInterval> | null = null;

      const flushBuffered = () => {
        // 等待阶段：缓冲区未达到启动阈值且流未结束时不输出
        if (!outputStarted && bufferedText.length < BUFFER_START_THRESHOLD && !streamDone) {
          return;
        }
        outputStarted = true;

        if (!bufferedText) return;

        // 计算自适应输出速率并平滑
        const targetRate = calculateOutputRate(bufferedText.length, streamDone);
        const smoothedRate = getSmoothedRate(targetRate);

        const take = bufferedText.slice(0, Math.max(1, smoothedRate));
        bufferedText = bufferedText.slice(take.length);
        assistantContent += take;
        setChatMessages(prev => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage && lastMessage.role === 'assistant') {
            const updatedMessage = { ...lastMessage, content: assistantContent };
            return [...prev.slice(0, -1), updatedMessage];
          }
          return prev;
        });
      };

      const ensureFlushTimer = () => {
        if (flushTimer) return;
        flushTimer = setInterval(() => {
          flushBuffered();
          // Stop timer if nothing pending
          if (!bufferedText) {
            clearInterval(flushTimer!);
            flushTimer = null;
          }
        }, STREAM_FLUSH_INTERVAL);
      };

      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) {
            streamDone = true;
            break;
          }

          const chunk = decoder.decode(value, { stream: true });
          bufferedText += chunk;
          ensureFlushTimer();
        }
        // Stream finished: flush remaining text smoothly
        streamDone = true;
        while (bufferedText) {
          flushBuffered();
          await new Promise(r => setTimeout(r, STREAM_FLUSH_INTERVAL));
        }
        if (flushTimer) {
          clearInterval(flushTimer);
          flushTimer = null;
        }
      } catch (streamError) {
        console.error('Streaming interrupted:', streamError);
        // 中断时先输出缓冲区剩余内容
        streamDone = true;
        if (bufferedText) {
          assistantContent += bufferedText;
          bufferedText = '';
        }
        // Preserve partial content if any; append hint instead of overwriting with error
        setChatMessages(prev => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage && lastMessage.role === 'assistant') {
            const content = assistantContent || (lastMessage.content ?? '');
            const updatedMessage = {
              ...lastMessage,
              content: content ? `${content}\n\n⚠️ 连接中断，请重试` : '⚠️ 连接中断，请重试'
            };
            return [...prev.slice(0, -1), updatedMessage];
          }
          return prev;
        });
        if (flushTimer) {
          clearInterval(flushTimer);
          flushTimer = null;
        }
        throw streamError;
      }

      if (isFirstMessage && sessionId) {
        // Reload sessions to get updated title
        await loadSessions();
      }

    } catch (error) {
      console.error('Error asking question:', error);
      // If the error was already handled in streaming (partial preserved), avoid overwriting
      if (!(error instanceof Error && error.message.includes('network'))) {
        setChatMessages(prev => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage && lastMessage.role === 'assistant') {
            const updatedMessage = { ...lastMessage, content: `Error: ${error instanceof Error ? error.message : 'Failed to get response.'}` };
            return [...prev.slice(0, -1), updatedMessage];
          }
          return prev;
        });
      }
    } finally {
      setChatLoading(false);
    }
  };

  // Idea task polling logic (refactored to accumulate history)
  const pollIdeaTaskStatus = async () => {
    if (!ideaTaskId) return;

    try {
      const status = await ideaAPI.getTaskStatus(ideaTaskId);
      const normalizedStatus = normalizeIdeaStatus(status.status);
      // reset consecutive error counter on success
      ideaErrorCountRef.current = 0;
      const normalized = { ...status, status: normalizedStatus };
      console.log('[Idea Polling] API Response:', JSON.stringify(normalized, null, 2));
      setIdeaTaskStatus(normalized);

      // Accumulate progress history (deduplicate by status+message)
      const progressMsg = status.current_progress || `状态: ${normalizedStatus}`;
      const progressKey = `${normalizedStatus}|${progressMsg}`;
      if (progressKey !== ideaProgressKeyRef.current) {
        ideaProgressKeyRef.current = progressKey;
        console.log('[Idea Polling] Adding new progress:', progressMsg);
        setIdeaProgressHistory(prev => [
          ...prev,
          {
            timestamp: Date.now(),
            status: normalizedStatus,
            progress: progressMsg,
            ideas: status.current_ideas
          }
        ]);
      }

      // Always check and update status even if progress message is same
      // (status might change from 'running' to 'awaiting_feedback' without progress change)
      console.log('[Idea Polling] Status:', status.status);

      // Update current ideas for display
      if (status.current_ideas) {
        setCurrentIdeas(status.current_ideas);
      }

      // Stop polling if completed or failed
      if (normalizedStatus === 'completed' || normalizedStatus === 'failed') {
        setIdeaPolling(false);
        setAwaitingFeedback(false);
        ideaPollingActiveRef.current = false;
        // Add final status to history
        setIdeaProgressHistory(prev => [...prev, {
          timestamp: Date.now(),
          status: normalizedStatus,
          progress: normalizedStatus === 'completed' ? '✅ 想法生成完成' : `❌ ${status.message || '生成失败'}`,
          ideas: status.current_ideas
        }]);
        return;
      }

      // Pause polling and show feedback UI if awaiting_feedback
      if (normalizedStatus === 'awaiting_feedback') {
        console.log('[Idea Polling] Status is awaiting_feedback! Pausing polling and showing feedback UI');
        console.log('[Idea Polling] Current ideas:', status.current_ideas?.slice(0, 200));
        setIdeaPolling(false);
        ideaPollingActiveRef.current = false;
        setAwaitingFeedback(true);
        // Add awaiting feedback status to history
        setIdeaProgressHistory(prev => {
          const lastEntry = prev[prev.length - 1];
          if (!lastEntry || lastEntry.status !== 'awaiting_feedback') {
            return [...prev, {
              timestamp: Date.now(),
              status: 'awaiting_feedback',
              progress: '💬 请提供您的反馈意见',
              ideas: status.current_ideas
            }];
          }
          return prev;
        });
        return;
      }

      // Calculate next interval with exponential backoff
      const nextInterval = calculateIdeaPollingInterval();
      setIdeaPollingInterval(nextInterval);

    } catch (error) {
      console.error('Error polling idea task status:', error);
      ideaErrorCountRef.current += 1;
      const attempt = ideaErrorCountRef.current;
      const message = error instanceof Error ? error.message : '未知错误';
      // Add error to history (with attempt count)
      setIdeaProgressHistory(prev => [...prev, {
        timestamp: Date.now(),
        status: 'error',
        progress: `❌ 轮询错误(${attempt}): ${message}`
      }]);

      // If transient error (<3 attempts), keep polling with backoff
      if (attempt < 3) {
        setIdeaPollingInterval(prev => Math.min(prev * 2, 20000));
        // keep polling active
        setIdeaPolling(true);
        ideaPollingActiveRef.current = true;
      } else {
        // Give up after several errors
        setIdeaPolling(false);
        ideaPollingActiveRef.current = false;
        setAwaitingFeedback(false);
      }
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

  // Handle feedback submission for idea generation
  const handleFeedbackSubmit = async (feedbackContent: string) => {
    if (!ideaTaskId || feedbackLoading) return;

    setFeedbackLoading(true);
    try {
      // Add feedback submission to history
      setIdeaProgressHistory(prev => [...prev, {
        timestamp: Date.now(),
        status: 'feedback_submitted',
        progress: feedbackContent ? `📝 已提交反馈: ${feedbackContent.slice(0, 50)}${feedbackContent.length > 50 ? '...' : ''}` : '⏭️ 跳过反馈'
      }]);

      await ideaAPI.submitFeedback(ideaTaskId, {
        content: feedbackContent
      });

      // Resume polling after successful feedback submission
      setAwaitingFeedback(false);
      setFeedbackInput('');
      setIdeaPolling(true);
      ideaPollingActiveRef.current = true;
      setIdeaPollingInterval(2000); // Reset polling interval

      toast.success('反馈已提交，继续生成想法...');
    } catch (error) {
      console.error('Error submitting feedback:', error);
      toast.error(`提交反馈失败: ${error instanceof Error ? error.message : '未知错误'}`);
      // Add error to history
      setIdeaProgressHistory(prev => [...prev, {
        timestamp: Date.now(),
        status: 'error',
        progress: `❌ 反馈提交失败: ${error instanceof Error ? error.message : '未知错误'}`
      }]);
    } finally {
      setFeedbackLoading(false);
    }
  };

  // Format timestamp for progress history display
  const formatProgressTime = (timestamp: number): string => {
    const date = new Date(timestamp);
    return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  };

  // Get status icon for progress entry
  const getProgressStatusIcon = (status: string): string => {
    switch (status) {
      case 'pending': return '⏳';
      case 'running': return '🔄';
      case 'awaiting_feedback': return '💬';
      case 'feedback_submitted': return '📝';
      case 'completed': return '✅';
      case 'failed': return '❌';
      case 'error': return '⚠️';
      default: return '📊';
    }
  };

  // Normalize idea task status from backend/external service
  const normalizeIdeaStatus = (raw?: string): 'pending' | 'running' | 'awaiting_feedback' | 'completed' | 'failed' => {
    if (!raw) return 'running';
    const lower = raw.toLowerCase();
    if ((lower.includes('await') || lower.includes('waiting')) && lower.includes('feedback')) return 'awaiting_feedback';
    if (lower.includes('pending')) return 'pending';
    if (lower.includes('complete')) return 'completed';
    if (lower.includes('fail') || lower.includes('error')) return 'failed';
    return 'running';
  };

  // Keep awaitingFeedback in sync with ideaTaskStatus changes (including on reload)
  useEffect(() => {
    const status = normalizeIdeaStatus(ideaTaskStatus?.status);
    if (status === 'awaiting_feedback') {
      setAwaitingFeedback(true);
      setIdeaPolling(false);
      ideaPollingActiveRef.current = false;
      // Ensure we have a visible history entry for feedback step
      const progressMsg = ideaTaskStatus?.current_progress || '💬 请提供您的反馈意见';
      const progressKey = `${status}|${progressMsg}`;
      if (progressKey !== ideaProgressKeyRef.current) {
        ideaProgressKeyRef.current = progressKey;
        setIdeaProgressHistory(prev => [
          ...prev,
          {
            timestamp: Date.now(),
            status,
            progress: progressMsg,
            ideas: ideaTaskStatus?.current_ideas
          }
        ]);
      }
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ideaTaskStatus?.status]);

  // Handle summary generation with SSE streaming
  const handleSummarize = async (style: 'blog' | 'beginner' | 'professional') => {
    if (summaryLoading) return;

    setSummaryLoading(true);
    setSummaryActiveStyle(style);

    // Extract content based on scope (uses shared extractNodeContent function)
    let textToSummarize = '';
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

      // 自适应缓冲状态
      let summaryContent = '';
      let textBuffer = '';
      let streamDone = false;
      let outputStarted = false;
      const getSmoothedRate = createRateSmoother();
      let flushTimer: ReturnType<typeof setInterval> | null = null;

      const flushSummaryBuffer = () => {
        // 等待阶段：缓冲区未达到启动阈值且流未结束时不输出
        if (!outputStarted && textBuffer.length < BUFFER_START_THRESHOLD && !streamDone) {
          return;
        }
        outputStarted = true;

        if (!textBuffer) return;

        // 计算自适应输出速率并平滑
        const targetRate = calculateOutputRate(textBuffer.length, streamDone);
        const smoothedRate = getSmoothedRate(targetRate);

        const take = textBuffer.slice(0, Math.max(1, smoothedRate));
        textBuffer = textBuffer.slice(take.length);
        summaryContent += take;
        setChatMessages(prev => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage && lastMessage.role === 'assistant') {
            const updatedMessage = { ...lastMessage, content: summaryContent };
            return [...prev.slice(0, -1), updatedMessage];
          }
          return prev;
        });
      };

      const ensureSummaryFlushTimer = () => {
        if (flushTimer) return;
        flushTimer = setInterval(() => {
          flushSummaryBuffer();
          if (!textBuffer) {
            clearInterval(flushTimer!);
            flushTimer = null;
          }
        }, STREAM_FLUSH_INTERVAL);
      };

      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) {
            streamDone = true;
            break;
          }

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
                  // 将新chunk添加到缓冲区，由flushTimer平滑输出
                  textBuffer += parsed.text || '';
                  ensureSummaryFlushTimer();
                } else if (currentEvent === 'complete') {
                  console.log('✅ Summary complete:', parsed.metadata);
                  // 流结束，等待缓冲区输出完成
                  streamDone = true;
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

        // 流结束后平滑输出剩余内容
        streamDone = true;
        while (textBuffer) {
          flushSummaryBuffer();
          await new Promise(r => setTimeout(r, STREAM_FLUSH_INTERVAL));
        }
        if (flushTimer) {
          clearInterval(flushTimer);
          flushTimer = null;
        }

        // 自动保存总结为节点笔记
        if (selectedNodeId && summaryContent && summaryContent.trim().length > 0) {
          try {
            const savedNote = await noteAPI.create(id!, selectedNodeId, {
              note_text: summaryContent.trim(),
              note_type: 'summary'
            });
            // 更新本地状态，新笔记显示在最前面
            setNodeNotes(prev => [savedNote, ...prev]);
            toast.success('总结已保存为笔记');
          } catch (saveError) {
            console.error('Failed to save summary as note:', saveError);
            toast.warning('总结保存失败，但内容仍显示在对话框中');
          }
        }
      } catch (streamError) {
        // 中断时先输出缓冲区剩余内容
        streamDone = true;
        if (textBuffer) {
          summaryContent += textBuffer;
          textBuffer = '';
        }
        if (flushTimer) {
          clearInterval(flushTimer);
          flushTimer = null;
        }
        throw streamError;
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
          {/* Help Button */}
          <button
            onClick={handleStartTour}
            className="p-2 text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover rounded-lg transition-all duration-200"
            title="查看引导"
          >
            <HelpCircle className="w-5 h-5" />
          </button>
        </div>
      </div>

      {/* Main content area: Left PDF (50%) + Right Panel (50%) */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left: PDF viewer */}
        <div className="w-1/2 border-r border-dark-border-subtle flex flex-col bg-dark-base" data-tour="pdf-viewer">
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
            className="flex-1 overflow-auto p-4 flex flex-col items-center bg-dark-elevated/50 relative"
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
                  onLoadError={onDocumentLoadError}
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
                  <div
                    className="space-y-4 transition-all duration-200"
                    style={{ marginLeft: 0 }}
                  >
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
                              {/* Annotation markers - left and right margins */}
                              {hasCoordinates && (() => {
                                const annotations = processAnnotationsForPage(
                                  highlightBoxes as Array<{ nodeId: string; page: number; bbox: [number, number, number, number] }>,
                                  mindmapData,
                                  pageNum,
                                  scale,
                                  612
                                );
                                const leftAnnotations = annotations.filter(a => a.side === 'left');
                                const rightAnnotations = annotations.filter(a => a.side === 'right');

                                return (
                                  <>
                                    {/* Left margin - positioned inside page for visibility */}
                                    {leftAnnotations.length > 0 && (
                                      <div
                                        className="absolute top-0 bottom-0 pointer-events-auto z-30"
                                        style={{
                                          width: 32,
                                          left: 4,
                                        }}
                                      >
                                        {leftAnnotations.map((annotation) => (
                                          <PdfAnnotation
                                            key={annotation.nodeId}
                                            data={annotation}
                                            isExpanded={expandedAnnotationId === annotation.nodeId}
                                            onToggle={() => handleAnnotationToggle(annotation.nodeId)}
                                            noteCount={nodeNotes.filter(n => n.node_id === annotation.nodeId).length}
                                          />
                                        ))}
                                      </div>
                                    )}

                                    {/* Right margin - positioned inside page for visibility */}
                                    {rightAnnotations.length > 0 && (
                                      <div
                                        className="absolute top-0 bottom-0 pointer-events-auto z-30"
                                        style={{
                                          width: 32,
                                          right: 4,
                                        }}
                                      >
                                        {rightAnnotations.map((annotation) => (
                                          <PdfAnnotation
                                            key={annotation.nodeId}
                                            data={annotation}
                                            isExpanded={expandedAnnotationId === annotation.nodeId}
                                            onToggle={() => handleAnnotationToggle(annotation.nodeId)}
                                            noteCount={nodeNotes.filter(n => n.node_id === annotation.nodeId).length}
                                          />
                                        ))}
                                      </div>
                                    )}
                                  </>
                                );
                              })()}

                              <Page
                                pageNumber={pageNum}
                                scale={scale}
                                renderTextLayer={true}
                                renderAnnotationLayer={true}
                              />

                              {/* Highlight overlay for expanded annotation */}
                              {hasCoordinates && expandedAnnotationId && highlightBoxes
                                .filter(box => box.page === pageNum && box.nodeId === expandedAnnotationId)
                                .map((box, index) => {
                                  const [xMin, yMin, xMax, yMax] = box.bbox;
                                  return (
                                    <div
                                      key={index}
                                      data-highlight-overlay
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        handleAnnotationToggle(box.nodeId);
                                      }}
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
                                      title="点击收起批注"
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

            {/* Bottom floating panel for expanded annotation */}
            {expandedAnnotationId && (() => {
              const expandedNode = mindmapData.find(n => (n.node_id || n.id) === expandedAnnotationId);
              if (!expandedNode) return null;
              const palette = getLevelPalette(expandedNode.level || 1);

              return (
                <div
                  ref={notesPanelRef}
                  className="sticky bottom-0 z-40 pointer-events-auto -mx-4"
                  style={{ width: 'calc(100% + 2rem)' }}
                >
                  <div
                    className="shadow-2xl backdrop-blur-md overflow-hidden flex flex-col"
                    style={{
                      background: palette.background,
                      borderTop: `1px solid ${palette.border}`,
                      height: notesPanelHeight,
                    }}
                  >
                    {/* Resize handle */}
                    <div
                      className="h-2 cursor-ns-resize flex items-center justify-center hover:bg-white/10 transition-colors group"
                      onMouseDown={handlePanelResizeStart}
                      style={{ borderBottom: `1px solid ${palette.border}` }}
                    >
                      <GripHorizontal className="w-4 h-4 opacity-30 group-hover:opacity-60" style={{ color: palette.text }} />
                    </div>

                    {/* Header */}
                    <div
                      className="px-4 py-2 flex items-center justify-between flex-shrink-0"
                      style={{ borderBottom: `1px solid ${palette.border}` }}
                    >
                      <div className="flex items-center gap-3 flex-1 min-w-0">
                        <div
                          className="w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0"
                          style={{ background: palette.iconBg }}
                        >
                          <FileText className="w-3.5 h-3.5 text-white" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <h3
                            className="text-sm font-semibold truncate"
                            style={{ color: palette.text }}
                          >
                            {expandedNode.title || '未命名节点'}
                          </h3>
                          <span
                            className="text-xs opacity-70"
                            style={{ color: palette.accent }}
                          >
                            Level {expandedNode.level} · 第 {expandedNode.page_number || '?'} 页
                          </span>
                        </div>
                      </div>
                      <button
                        onClick={() => setExpandedAnnotationId(null)}
                        className="p-1.5 rounded-lg hover:bg-white/10 transition-colors flex-shrink-0"
                        style={{ color: palette.text }}
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>

                    {/* Content - User notes for this node */}
                    <div
                      className="px-4 py-2 overflow-y-auto flex-1"
                    >
                      {(() => {
                        // Find user notes for this node
                        const nodeId = expandedNode.node_id || expandedNode.id;
                        // 排序：session_summary在最前面，然后按时间倒序
                        const noteTypeOrder = { 'session_summary': 0, 'summary': 1, 'qa': 2, 'note': 3 };
                        const notes = nodeNotes
                          .filter(n => n.node_id === nodeId)
                          .sort((a, b) => {
                            const orderA = noteTypeOrder[a.note_type] ?? 4;
                            const orderB = noteTypeOrder[b.note_type] ?? 4;
                            if (orderA !== orderB) return orderA - orderB;
                            // 同类型按时间倒序
                            return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime();
                          });

                        if (notes.length > 0) {
                          return (
                            <div className="space-y-2">
                              {notes.map((note, idx) => {
                                const isExpanded = expandedNoteIds.has(note.id);
                                const noteLabel = note.note_type === 'session_summary' ? '会话总结' : note.note_type === 'summary' ? '总结' : note.note_type === 'qa' ? '问答' : '笔记';

                                return (
                                  <div
                                    key={note.id}
                                    className="rounded-lg overflow-hidden"
                                    style={{ background: 'rgba(255,255,255,0.05)' }}
                                  >
                                    {/* Note header - clickable to expand/collapse */}
                                    <div
                                      className="flex items-center gap-2 px-3 py-2 cursor-pointer hover:bg-white/5 transition-colors"
                                      onClick={() => toggleNoteExpansion(note.id)}
                                    >
                                      <button
                                        className="p-0.5 rounded transition-transform"
                                        style={{ color: palette.accent }}
                                      >
                                        {isExpanded ? (
                                          <ChevronDown className="w-3.5 h-3.5" />
                                        ) : (
                                          <ChevronRight className="w-3.5 h-3.5" />
                                        )}
                                      </button>
                                      <div
                                        className="w-5 h-5 rounded flex items-center justify-center"
                                        style={{ background: palette.iconBg }}
                                      >
                                        <Pencil className="w-3 h-3 text-white" />
                                      </div>
                                      <span
                                        className="text-xs font-medium"
                                        style={{ color: palette.accent }}
                                      >
                                        {noteLabel} {idx + 1}
                                      </span>
                                      {!isExpanded && (
                                        <span
                                          className="text-xs opacity-50 truncate flex-1 max-w-[200px]"
                                          style={{ color: palette.text }}
                                        >
                                          {note.note_text.slice(0, 50)}...
                                        </span>
                                      )}
                                      <span
                                        className="text-xs opacity-40 ml-auto"
                                        style={{ color: palette.text }}
                                      >
                                        {new Date(note.updated_at).toLocaleDateString()}
                                      </span>
                                      <button
                                        onClick={async (e) => {
                                          e.stopPropagation();
                                          try {
                                            await noteAPI.delete(note.id);
                                            setNodeNotes(prev => prev.filter(n => n.id !== note.id));
                                            toast.success('笔记已删除');
                                          } catch (err) {
                                            console.error('Failed to delete note:', err);
                                            toast.error('删除失败');
                                          }
                                        }}
                                        className="p-1 rounded hover:bg-white/10 transition-colors opacity-40 hover:opacity-100"
                                        style={{ color: palette.text }}
                                        title="删除笔记"
                                      >
                                        <Trash2 className="w-3.5 h-3.5" />
                                      </button>
                                    </div>

                                    {/* Note content - collapsible */}
                                    {isExpanded && (
                                      <div
                                        className="px-3 pb-3 pt-1 text-sm leading-relaxed prose prose-sm prose-invert max-w-none"
                                        style={{ color: palette.summary }}
                                      >
                                        <MarkdownRenderer content={note.note_text} />
                                      </div>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          );
                        }

                        // No user notes - show placeholder
                        return (
                          <div className="flex flex-col items-center justify-center py-4 text-center">
                            <div
                              className="w-10 h-10 rounded-xl flex items-center justify-center mb-2"
                              style={{ background: 'rgba(255,255,255,0.05)' }}
                            >
                              <Pencil className="w-4 h-4 opacity-40" style={{ color: palette.accent }} />
                            </div>
                            <p
                              className="text-sm opacity-60"
                              style={{ color: palette.text }}
                            >
                              暂无笔记
                            </p>
                            <p
                              className="text-xs opacity-40 mt-1"
                              style={{ color: palette.text }}
                            >
                              选中此节点后，可在右侧对话区进行总结或问答
                            </p>
                          </div>
                        );
                      })()}

                      {/* Tags if available */}
                      {expandedNode.tags && expandedNode.tags.length > 0 && (
                        <div className="mt-3 pt-3 flex flex-wrap gap-1.5" style={{ borderTop: `1px solid ${palette.border}` }}>
                          {expandedNode.tags.map((tag, idx) => (
                            <span
                              key={idx}
                              className="px-2 py-0.5 rounded-full text-xs"
                              style={{
                                background: 'rgba(255,255,255,0.1)',
                                color: palette.accent,
                              }}
                            >
                              {tag}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>

                  </div>
                </div>
              );
            })()}
          </div>
        </div>

        {/* Right: Mindmap (top) + Chat Area (bottom) */}
        <div className="w-1/2 flex flex-col">
          {/* Top: Mindmap */}
          <div
            className={`border-b border-dark-border-subtle relative transition-all duration-300 min-h-0 ${
              mindmapCollapsed ? 'h-12 flex-none' : 'flex-1'
            }`}
            data-tour="mindmap-area"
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
                      onClick={() => handleCreateNewSession()}
                      disabled={sessionSummarizing}
                      className={`w-7 h-7 rounded-lg bg-dark-elevated hover:bg-dark-hover items-center justify-center transition-colors ${sessionsCollapsed ? 'hidden' : 'flex'} ${sessionSummarizing ? 'opacity-50 cursor-not-allowed' : ''}`}
                      title={sessionSummarizing ? '正在总结会话...' : '新建会话'}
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
                            handleSessionSwitch(session.id);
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
                        data-tour="chat-toggle"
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
                        data-tour="idea-toggle"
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
                      <div className="mt-2 flex items-center gap-2 bg-accent-blue/10 border border-accent-blue/20 rounded-lg px-3 py-1.5">
                        <MapPin className="w-3.5 h-3.5 text-accent-blue shrink-0" />
                        <span className="text-xs text-accent-blue font-medium">当前上下文:</span>
                        <span className="text-xs text-zinc-300 truncate flex-1" title={selectedNode.summary || undefined}>
                          {getNodeDisplayName(selectedNode)}
                        </span>
                        <button
                          onClick={clearSelectedNodeContext}
                          className="p-0.5 hover:bg-accent-blue/20 rounded transition-colors shrink-0"
                          title="清除上下文，回到全文模式"
                        >
                          <X className="w-3.5 h-3.5 text-zinc-400 hover:text-zinc-200" />
                        </button>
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
                {/* Idea mode: Progress history display - 卡片式布局 */}
                {chatMode === 'idea' && ideaProgressHistory.length > 0 ? (
                  <div className="space-y-3">
                    {/* 整体进度条 */}
                    <div className="bg-dark-elevated rounded-xl p-3 border border-dark-border-subtle">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-xs font-medium text-zinc-300">📊 想法生成进度</span>
                        <span className="text-xs text-zinc-500">{overallProgress}%</span>
                      </div>
                      <div className="h-1.5 bg-dark-base rounded-full overflow-hidden">
                        <div
                          className="h-full bg-gradient-to-r from-accent-purple to-accent-blue rounded-full transition-all duration-500"
                          style={{ width: `${overallProgress}%` }}
                        />
                      </div>
                      {currentStage && (
                        <div className="mt-2 text-[10px] text-zinc-500">
                          当前阶段：<span className="text-accent-purple">{currentStage.name}</span>
                        </div>
                      )}
                    </div>

                    {/* 阶段卡片列表 */}
                    {progressStages.map((stage) => {
                      // 只显示有消息的阶段或待执行状态
                      if (stage.messages.length === 0 && stage.status === 'pending') {
                        // 显示待执行阶段的简化卡片
                        return (
                          <div
                            key={stage.id}
                            className="bg-dark-elevated/50 rounded-xl border border-dark-border-subtle/50 overflow-hidden"
                          >
                            <div className="px-3 py-2.5 flex items-center justify-between">
                              <div className="flex items-center gap-2">
                                <span className="text-sm">⏳</span>
                                <span className="text-xs text-zinc-500">{stage.name}</span>
                              </div>
                              <span className="text-[10px] px-1.5 py-0.5 rounded bg-zinc-700/30 text-zinc-500">
                                待执行
                              </span>
                            </div>
                          </div>
                        );
                      }

                      const isRefinementWithFeedback = stage.id === 'refinement' && awaitingFeedback;

                      // 如果没有消息且不是等待反馈的refinement阶段，则不渲染
                      if (stage.messages.length === 0 && !isRefinementWithFeedback) return null;

                      // 等待反馈时强制展开refinement阶段
                      const isCollapsed = collapsedStages.has(stage.id) && !isRefinementWithFeedback;
                      // 当等待反馈时，强制将refinement阶段标记为活动状态
                      const effectiveStatus = isRefinementWithFeedback ? 'awaiting_feedback' : stage.status;
                      const isActive = effectiveStatus === 'running' || effectiveStatus === 'awaiting_feedback';

                      // 获取阶段状态图标和颜色
                      const getStageIcon = () => {
                        switch (effectiveStatus) {
                          case 'completed': return '✅';
                          case 'failed': return '❌';
                          case 'awaiting_feedback': return '💬';
                          case 'running': return '🔄';
                          default: return '⏳';
                        }
                      };

                      const getStageStatusColor = () => {
                        switch (effectiveStatus) {
                          case 'completed': return 'bg-green-500/20 text-green-400';
                          case 'failed': return 'bg-red-500/20 text-red-400';
                          case 'awaiting_feedback': return 'bg-yellow-500/20 text-yellow-400';
                          case 'running': return 'bg-blue-500/20 text-blue-400';
                          default: return 'bg-zinc-700/30 text-zinc-500';
                        }
                      };

                      const getStageStatusText = () => {
                        switch (effectiveStatus) {
                          case 'completed': return '已完成';
                          case 'failed': return '失败';
                          case 'awaiting_feedback': return '等待反馈';
                          case 'running': return '进行中';
                          default: return '待执行';
                        }
                      };

                      // 格式化相对时间
                      const formatRelativeTime = (timestamp?: number) => {
                        if (!timestamp) return '';
                        const diff = Date.now() - timestamp;
                        if (diff < 60000) return `${Math.floor(diff / 1000)}秒前`;
                        if (diff < 3600000) return `${Math.floor(diff / 60000)}分钟前`;
                        return formatProgressTime(timestamp);
                      };

                      return (
                        <div
                          key={stage.id}
                          className={`rounded-xl border overflow-hidden transition-all duration-200 ${
                            isActive
                              ? 'bg-dark-elevated border-accent-purple/30'
                              : 'bg-dark-elevated border-dark-border-subtle'
                          }`}
                        >
                          {/* 卡片头部 - 可点击折叠 */}
                          <div
                            onClick={() => toggleStageCollapse(stage.id)}
                            className="px-3 py-2.5 flex items-center justify-between cursor-pointer hover:bg-dark-hover/50 transition-colors"
                          >
                            <div className="flex items-center gap-2">
                              <span className="text-sm">{getStageIcon()}</span>
                              <span className={`text-xs font-medium ${isActive ? 'text-zinc-200' : 'text-zinc-400'}`}>
                                {stage.name}
                              </span>
                              {stage.endTime && (
                                <span className="text-[10px] text-zinc-600">
                                  • {formatRelativeTime(stage.endTime)}
                                </span>
                              )}
                            </div>
                            <div className="flex items-center gap-2">
                              <span className={`text-[10px] px-1.5 py-0.5 rounded ${getStageStatusColor()}`}>
                                {getStageStatusText()}
                              </span>
                              <ChevronDown
                                className={`w-3.5 h-3.5 text-zinc-500 transition-transform duration-200 ${
                                  isCollapsed ? '' : 'rotate-180'
                                }`}
                              />
                            </div>
                          </div>

                          {/* 卡片内容 - 可折叠 */}
                          <div
                            className={`overflow-hidden transition-all duration-300 ${
                              isCollapsed ? 'max-h-0 opacity-0' : 'max-h-[600px] opacity-100'
                            }`}
                          >
                            <div className="px-3 pb-3 space-y-2">
                              {/* 阶段内的消息列表 */}
                              {stage.messages.map((entry, idx) => (
                                <div
                                  key={idx}
                                  className="flex items-start gap-2 pl-2 border-l-2 border-dark-border-subtle"
                                >
                                  <div className="flex-1 py-1">
                                    <div className="flex items-center gap-2 mb-0.5">
                                      <span className="text-[10px] text-zinc-600">
                                        {formatProgressTime(entry.timestamp)}
                                      </span>
                                    </div>
                                    <p className="text-xs text-zinc-300 whitespace-pre-wrap leading-relaxed">
                                      {translateProgress(entry.progress)}
                                    </p>
                                  </div>
                                </div>
                              ))}

                              {/* 想法优化阶段：显示当前想法和反馈输入 */}
                              {isRefinementWithFeedback && (
                                <>
                                  {/* 当前想法展示（如果有） */}
                                  {currentIdeas && (
                                    <div className="bg-gradient-to-br from-accent-purple/10 to-accent-blue/10 rounded-lg p-3 border border-accent-purple/20 mt-2">
                                      <div className="flex items-center gap-2 mb-2">
                                        <Lightbulb className="w-3.5 h-3.5 text-accent-purple" />
                                        <span className="text-[10px] font-medium text-zinc-300">当前生成的想法</span>
                                      </div>
                                      <div className="text-xs text-zinc-400 whitespace-pre-wrap leading-relaxed max-h-[200px] overflow-y-auto">
                                        {currentIdeas}
                                      </div>
                                    </div>
                                  )}

                                  {/* 反馈输入框 */}
                                  <div className="bg-dark-base rounded-lg p-3 border border-yellow-500/20 mt-2">
                                    <div className="flex items-center gap-2 mb-2">
                                      <MessageCircle className="w-3.5 h-3.5 text-yellow-400" />
                                      <span className="text-[10px] font-medium text-yellow-400">请提供您的反馈</span>
                                    </div>
                                    <p className="text-[10px] text-zinc-500 mb-2">
                                      输入反馈来引导改进方向，或点击"跳过"继续
                                    </p>
                                    <textarea
                                      value={feedbackInput}
                                      onChange={(e) => setFeedbackInput(e.target.value)}
                                      placeholder="输入您的反馈意见..."
                                      className="w-full bg-dark-elevated border border-dark-border-subtle rounded-lg px-2.5 py-2 text-xs text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:ring-1 focus:ring-yellow-500/50 resize-none"
                                      rows={2}
                                      disabled={feedbackLoading}
                                    />
                                    <div className="flex items-center gap-2 mt-2">
                                      <button
                                        onClick={() => handleFeedbackSubmit(feedbackInput)}
                                        disabled={feedbackLoading}
                                        className="flex-1 flex items-center justify-center gap-1 px-2.5 py-1.5 bg-accent-purple hover:bg-accent-purple/80 text-white rounded-lg text-[10px] font-medium transition-colors disabled:opacity-50"
                                      >
                                        {feedbackLoading ? (
                                          <>
                                            <RefreshCw className="w-3 h-3 animate-spin" />
                                            <span>提交中...</span>
                                          </>
                                        ) : (
                                          <>
                                            <Send className="w-3 h-3" />
                                            <span>提交反馈</span>
                                          </>
                                        )}
                                      </button>
                                      <button
                                        onClick={() => handleFeedbackSubmit('')}
                                        disabled={feedbackLoading}
                                        className="px-2.5 py-1.5 bg-dark-elevated hover:bg-dark-hover text-zinc-400 rounded-lg text-[10px] font-medium transition-colors border border-dark-border-subtle disabled:opacity-50"
                                      >
                                        跳过
                                      </button>
                                    </div>
                                  </div>
                                </>
                              )}
                            </div>
                          </div>
                        </div>
                      );
                    })}

                    {/* Fallback feedback card: ensure feedback UI shows even if stage grouping misses */}
                    {awaitingFeedback && (
                      <div className="mt-3 bg-dark-elevated border border-yellow-500/30 rounded-xl p-3 space-y-3">
                        {currentIdeas && (
                          <div className="bg-gradient-to-br from-accent-purple/10 to-accent-blue/10 rounded-lg p-3 border border-accent-purple/20">
                            <div className="flex items-center gap-2 mb-2">
                              <Lightbulb className="w-3.5 h-3.5 text-accent-purple" />
                              <span className="text-[10px] font-medium text-zinc-300">当前生成的想法</span>
                            </div>
                            <div className="text-xs text-zinc-400 whitespace-pre-wrap leading-relaxed max-h-[200px] overflow-y-auto">
                              {currentIdeas}
                            </div>
                          </div>
                        )}
                        <div className="bg-dark-base rounded-lg p-3 border border-yellow-500/20">
                          <div className="flex items-center gap-2 mb-2">
                            <MessageCircle className="w-3.5 h-3.5 text-yellow-400" />
                            <span className="text-[10px] font-medium text-yellow-400">请提供您的反馈</span>
                          </div>
                          <p className="text-[10px] text-zinc-500 mb-2">
                            输入反馈来引导改进方向，或点击"跳过"继续
                          </p>
                          <textarea
                            value={feedbackInput}
                            onChange={(e) => setFeedbackInput(e.target.value)}
                            placeholder="输入您的反馈意见..."
                            className="w-full bg-dark-elevated border border-dark-border-subtle rounded-lg px-2.5 py-2 text-xs text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:ring-1 focus:ring-yellow-500/50 resize-none"
                            rows={2}
                            disabled={feedbackLoading}
                          />
                          <div className="flex items-center gap-2 mt-2">
                            <button
                              onClick={() => handleFeedbackSubmit(feedbackInput)}
                              disabled={feedbackLoading}
                              className="flex-1 flex items-center justify-center gap-1 px-2.5 py-1.5 bg-accent-purple hover:bg-accent-purple/80 text-white rounded-lg text-[10px] font-medium transition-colors disabled:opacity-50"
                            >
                              {feedbackLoading ? (
                                <>
                                  <RefreshCw className="w-3 h-3 animate-spin" />
                                  <span>提交中...</span>
                                </>
                              ) : (
                                <>
                                  <Send className="w-3 h-3" />
                                  <span>提交反馈</span>
                                </>
                              )}
                            </button>
                            <button
                              onClick={() => handleFeedbackSubmit('')}
                              disabled={feedbackLoading}
                              className="px-2.5 py-1.5 bg-dark-elevated hover:bg-dark-hover text-zinc-400 rounded-lg text-[10px] font-medium transition-colors border border-dark-border-subtle disabled:opacity-50"
                            >
                              跳过
                            </button>
                          </div>
                        </div>
                      </div>
                    )}

                    {/* 轮询指示器 */}
                    {ideaPolling && (
                      <div className="flex items-center gap-2 px-3 py-2 bg-dark-elevated/50 rounded-lg border border-dark-border-subtle">
                        <div className="flex items-center gap-1">
                          <span className="w-1.5 h-1.5 bg-accent-purple rounded-full animate-pulse" style={{ animationDelay: '0s' }}></span>
                          <span className="w-1.5 h-1.5 bg-accent-purple rounded-full animate-pulse" style={{ animationDelay: '0.2s' }}></span>
                          <span className="w-1.5 h-1.5 bg-accent-purple rounded-full animate-pulse" style={{ animationDelay: '0.4s' }}></span>
                        </div>
                        <span className="text-[10px] text-zinc-500">正在生成中...</span>
                      </div>
                    )}

                    {/* 完成阶段：显示最终想法 */}
                    {ideaTaskStatus?.status === 'completed' && currentIdeas && !awaitingFeedback && (
                      <div className="bg-gradient-to-br from-accent-purple/10 to-accent-blue/10 rounded-xl p-4 border border-accent-purple/20">
                        <div className="flex items-center gap-2 mb-3">
                          <Lightbulb className="w-4 h-4 text-accent-purple" />
                          <span className="text-xs font-medium text-zinc-200">🎉 最终生成的想法</span>
                        </div>
                        <div className="text-xs text-zinc-300 whitespace-pre-wrap leading-relaxed max-h-[300px] overflow-y-auto">
                          {currentIdeas}
                        </div>
                      </div>
                    )}
                  </div>
                ) : chatMessages.length === 0 && chatMode !== 'idea' ? (
                  <div className="h-full flex items-center justify-center">
                    <p className="text-xs text-zinc-600">
                      {chatMode === 'qa'
                        ? (selectedNode ? `询问「${getNodeDisplayName(selectedNode)}」相关内容` : '询问整篇论文')
                        : (selectedNode ? `基于「${getNodeDisplayName(selectedNode)}」生成想法` : '与AI协作生成想法')}
                    </p>
                  </div>
                ) : chatMode === 'idea' && ideaProgressHistory.length === 0 ? (
                  <div className="h-full flex items-center justify-center">
                    <p className="text-xs text-zinc-600">
                      {selectedNode ? `基于「${getNodeDisplayName(selectedNode)}」生成想法` : '输入约束条件开始生成想法'}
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
                        ) : msg.role === 'assistant' ? (
                          <MarkdownRenderer content={msg.content || ''} />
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
                <div data-tour="summary-buttons">
                  <SummaryButtons
                    onSummarize={handleSummarize}
                    disabled={chatLoading || summaryLoading}
                    loading={summaryLoading}
                    activeStyle={summaryActiveStyle}
                    photonCost={getCost('summary')}
                  />
                </div>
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
                        ? (selectedNode ? `询问「${getNodeDisplayName(selectedNode)}」相关内容...` : "询问整篇论文...")
                        : (selectedNode ? `基于「${getNodeDisplayName(selectedNode)}」生成想法...` : "生成创新想法...")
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
