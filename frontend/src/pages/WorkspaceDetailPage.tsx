import { useEffect, useState, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Loader2, Eye, AlertCircle, Upload, FileText, Link2, FileX, ChevronDown, ChevronUp, Search, HelpCircle } from 'lucide-react';
import { workspaceAPI, paperAPI, mindmapAPI, searchAPI, Workspace, Paper, TaskStatus } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import FileUploadModal from '../components/FileUploadModal';
import SearchProgressIndicator from '../components/SearchProgressIndicator';
import EnhancedSearchResultCard from '../components/EnhancedSearchResultCard';
import StructuredSearchForm from '../components/StructuredSearchForm';
import { PhotonBadge } from '../components/PhotonBadge';
import { usePaymentConfig } from '../hooks/usePaymentConfig';
import PaperActionMenu from '../components/PaperActionMenu';
import { useTourContext } from '../components/tour';
import { workspaceDetailTourConfig } from '../components/tour/tourSteps';

export default function WorkspaceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { getCost } = usePaymentConfig();
  const { startTour, hasCompletedTour } = useTourContext();

  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [papers, setPapers] = useState<Paper[]>([]);
  const [paperStates, setPaperStates] = useState<Record<string, 'idle' | 'parsing' | 'ready' | 'error'>>({});
  const [paperProgress, setPaperProgress] = useState<Record<string, number>>({});

  // 跟踪正在轮询的任务，避免重复轮询
  const pollingTasksRef = useRef<Set<string>>(new Set());

  // Search state
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [lastSearchQuery, setLastSearchQuery] = useState('');
  const [totalSearchResults, setTotalSearchResults] = useState(0);
  const [searchPerformed, setSearchPerformed] = useState(false);

  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [taskStatus, setTaskStatus] = useState<TaskStatus | undefined>(undefined);
  const [errorMessage, setErrorMessage] = useState<string>('');
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);

  // Mobile: collapsed saved papers panel
  const [isSavedPapersExpanded, setIsSavedPapersExpanded] = useState(false);

  useEffect(() => {
    if (id && user) {
      loadWorkspace();
      loadPapers();
    }
  }, [id, user]);

  // Auto-start tour for first-time users
  useEffect(() => {
    if (!loading && workspace && !hasCompletedTour('workspace-detail')) {
      // Delay to ensure DOM is ready
      const timer = setTimeout(() => {
        startTour(workspaceDetailTourConfig);
      }, 500);
      return () => clearTimeout(timer);
    }
  }, [loading, workspace, hasCompletedTour, startTour]);

  // Manual tour trigger
  const handleStartTour = () => {
    startTour(workspaceDetailTourConfig);
  };

  const loadWorkspace = async () => {
    try {
      const data = await workspaceAPI.get(id!);
      setWorkspace(data);
    } catch (error) {
      console.error('Error loading workspace:', error);
      navigate('/workspaces');
    }
  };

  const loadPapers = async () => {
    try {
      const result = await paperAPI.listByWorkspace(id!);
      const data = result.data || [];
      const sortedData = data.sort((a, b) =>
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
      );
      setPapers(sortedData);

      if (sortedData.length > 0) {
        checkMindmapStatus(sortedData);
      }
    } catch (error) {
      console.error('Error loading papers:', error);
    } finally {
      setLoading(false);
    }
  };

  // 统一的轮询函数：轮询思维导图生成任务进度
  const pollMindmapProgress = useCallback((paperId: string, taskId: string) => {
    // 如果已经在轮询这个任务，跳过
    if (pollingTasksRef.current.has(taskId)) {
      console.log(`任务 ${taskId} 已在轮询中，跳过`);
      return;
    }

    pollingTasksRef.current.add(taskId);
    console.log(`开始轮询任务 ${taskId} (paper: ${paperId})`);

    const pollInterval = 2000;
    const maxPolls = 150;
    let pollCount = 0;

    const poll = async (): Promise<void> => {
      try {
        pollCount++;
        const progressResult = await mindmapAPI.getProgress(taskId);
        const { status, progress } = progressResult.data;

        console.log(`任务 ${taskId} 进度: ${status} - ${progress}%`);

        setPaperProgress(prev => ({ ...prev, [paperId]: progress }));

        if (status === 'completed') {
          // 完成后调用 complete 保存结果
          await mindmapAPI.complete(taskId, paperId);

          setPaperStates(prev => ({ ...prev, [paperId]: 'ready' }));
          setPaperProgress(prev => ({ ...prev, [paperId]: 100 }));
          pollingTasksRef.current.delete(taskId);
          setErrorMessage('');

          // 自动跳转（如果当前已在论文阅读页面则不跳转）
          setTimeout(() => {
            if (!window.location.pathname.startsWith('/papers/')) {
              navigate(`/papers/${paperId}`);
            }
          }, 500);
          return;
        } else if (status === 'failed') {
          throw new Error('思维导图生成失败');
        } else if (pollCount >= maxPolls) {
          throw new Error('思维导图生成超时，请稍后刷新页面查看');
        } else {
          setTimeout(poll, pollInterval);
        }
      } catch (error: any) {
        console.error('轮询进度错误:', error);
        setPaperStates(prev => ({ ...prev, [paperId]: 'error' }));
        setPaperProgress(prev => ({ ...prev, [paperId]: 0 }));
        pollingTasksRef.current.delete(taskId);
        // Clear local mindmap_task_id to allow retry
        setPapers(prev => prev.map(p =>
          p.id === paperId ? { ...p, mindmap_task_id: undefined } : p
        ));
        setErrorMessage(`思维导图生成失败：${error.message || '未知错误'}`);
      }
    };

    // 立即开始第一次轮询
    setTimeout(poll, 500);
  }, [navigate]);

  const checkMindmapStatus = useCallback(async (papersList: Paper[]) => {
    const states: Record<string, 'idle' | 'parsing' | 'ready' | 'error'> = {};
    const progressMap: Record<string, number> = {};

    for (const paper of papersList) {
      const hasMindmap = paper.has_mindmap || (paper.mindmap_node_count ?? 0) > 0;

      if (paper.mindmap_task_id) {
        // 先验证任务是否仍然有效
        try {
          const progressResult = await mindmapAPI.getProgress(paper.mindmap_task_id);
          const { status } = progressResult.data;

          if (status === 'failed') {
            // 任务已失败/过期，清除 task_id，设为 idle 允许重试
            console.log(`任务 ${paper.mindmap_task_id} 已过期，清除并允许重试`);
            setPapers(prev => prev.map(p =>
              p.id === paper.id ? { ...p, mindmap_task_id: undefined } : p
            ));
            states[paper.id] = 'idle';
            progressMap[paper.id] = 0;
          } else if (status === 'completed') {
            // 任务已完成但未保存，尝试完成保存
            states[paper.id] = 'parsing';
            progressMap[paper.id] = 90;
            pollMindmapProgress(paper.id, paper.mindmap_task_id);
          } else {
            // 任务仍在进行中，恢复轮询
            states[paper.id] = 'parsing';
            progressMap[paper.id] = progressResult.data.progress || 10;
            pollMindmapProgress(paper.id, paper.mindmap_task_id);
          }
        } catch (error) {
          // 验证失败（如网络错误），清除 task_id 并设为 idle
          console.error(`验证任务 ${paper.mindmap_task_id} 失败:`, error);
          setPapers(prev => prev.map(p =>
            p.id === paper.id ? { ...p, mindmap_task_id: undefined } : p
          ));
          states[paper.id] = 'idle';
          progressMap[paper.id] = 0;
        }
      } else if (hasMindmap) {
        states[paper.id] = 'ready';
        progressMap[paper.id] = 100;
      } else {
        states[paper.id] = 'idle';
      }
    }

    setPaperStates(states);
    setPaperProgress(prev => ({ ...prev, ...progressMap }));
  }, [pollMindmapProgress]);

  const handleSearch = async (queryToSearch: string) => {
    if (!queryToSearch.trim()) return;

    setSearching(true);
    setErrorMessage('');
    setSearchPerformed(true);
    setSearchResults([]);
    setLastSearchQuery(queryToSearch);

    try {
      const createResponse = await searchAPI.createTask(queryToSearch, 10, id);
      let currentTaskId = createResponse.task_id;

      console.log(`搜索任务已创建: ${currentTaskId}`);

      const pollInterval = 1000;
      const maxPolls = 120;
      let pollCount = 0;

      const pollProgress = async (): Promise<void> => {
        try {
          pollCount++;

          const status = await searchAPI.getTaskStatus(currentTaskId);

          console.log(`任务进度: ${status.status} - ${status.progress?.overall_percent || 0}%`);

          setTaskStatus(status);

          // Handle queue task completion - switch to polling actual search task
          if (status.status === 'completed' && status.search_task_id && !status.results) {
            console.log(`队列任务完成，切换到搜索代理任务: ${status.search_task_id}`);
            currentTaskId = status.search_task_id;
            pollCount = 0;  // Reset poll count for the new task
            setTimeout(pollProgress, pollInterval);
            return;
          }

          // Handle search agent task completion with results
          if (status.status === 'completed') {
            if (status.results?.results) {
              const papers = status.results.results;
              setSearchResults(papers);
              setTotalSearchResults(papers.length);
              console.log(`搜索完成，找到 ${papers.length} 篇论文`);
            } else {
              setErrorMessage('搜索完成，但没有找到结果');
              setSearchResults([]);
              setTotalSearchResults(0);
            }

            setTimeout(() => setSearching(false), 1000);
            return;
          }

          if (status.status === 'failed') {
            const errorMsg = status.error || status.message || '搜索失败，请重试';
            console.error('搜索任务失败:', errorMsg);
            setErrorMessage(errorMsg);
            setSearchResults([]);
            setTotalSearchResults(0);
            setSearching(false);
            return;
          }

          if (pollCount >= maxPolls) {
            console.error('搜索任务超时');
            setErrorMessage('搜索超时，请重试或尝试简化查询');
            setSearchResults([]);
            setTotalSearchResults(0);
            setSearching(false);
            return;
          }

          // Continue polling for queued, running, or in-progress states
          setTimeout(pollProgress, pollInterval);
        } catch (error: any) {
          console.error('轮询任务状态失败:', error);
          setErrorMessage(error.message || '获取搜索进度失败');
          setSearchResults([]);
          setTotalSearchResults(0);
          setSearching(false);
        }
      };

      setTimeout(pollProgress, pollInterval);

    } catch (error: any) {
      console.error('创建搜索任务失败:', error);
      setErrorMessage(error.message || '创建搜索任务失败，请稍后重试');
      setSearchResults([]);
      setTotalSearchResults(0);
      setSearching(false);

      setTaskStatus({
        task_id: '',
        status: 'failed',
        error: error.message || '搜索失败',
      });
    }
  };

  const [addedPaperIds, setAddedPaperIds] = useState<Set<string>>(new Set());

  const isPaperInWorkspace = (searchPaper: any): boolean => {
    const searchId = searchPaper.semantic_scholar_id || searchPaper.id;
    if (searchId) {
      const exists = papers.some(p =>
        p.semantic_scholar_id === searchId ||
        p.semantic_scholar_id === searchPaper.id
      );
      if (exists) return true;
    }
    const searchTitle = searchPaper.title?.toLowerCase().trim();
    if (searchTitle) {
      return papers.some(p => p.title?.toLowerCase().trim() === searchTitle);
    }
    return false;
  };

  const savePaper = async (paper: any) => {
    try {
      const data = await paperAPI.create({
        workspace_id: id!,
        semantic_scholar_id: paper.semantic_scholar_id || paper.id,
        title: paper.title,
        authors: paper.authors,
        abstract: paper.abstract,
        publication_year: paper.publication_year,
        venue: paper.venue,
        citation_count: paper.citation_count,
        pdf_url: paper.pdf_url,
      });

      setPapers([data, ...papers]);
      setPaperStates({ ...paperStates, [data.id]: 'idle' });
      if (paper.id) {
        setAddedPaperIds(prev => new Set(prev).add(paper.id));
      }
    } catch (error) {
      console.error('Error saving paper:', error);
      setErrorMessage('保存论文失败，请稍后重试');
    }
  };

  const generateMindmap = async (paperId: string, force: boolean = false) => {
    try {
      const paper = papers.find(p => p.id === paperId);
      if (!paper || !paper.effective_pdf_url) {
        setErrorMessage('论文PDF链接不可用');
        return;
      }

      // 如果当前状态是 error，强制重试
      const currentState = paperStates[paperId];
      const shouldForce = force || currentState === 'error';

      setPaperStates(prev => ({ ...prev, [paperId]: 'parsing' }));
      setPaperProgress(prev => ({ ...prev, [paperId]: 0 }));
      setErrorMessage('');

      const parseResult = await mindmapAPI.parse(paperId, paper.effective_pdf_url, shouldForce);
      const taskId = parseResult.data.task_id;

      // 使用统一的轮询函数
      pollMindmapProgress(paperId, taskId);

    } catch (error: any) {
      console.error('Error generating mindmap:', error);
      setPaperStates(prev => ({ ...prev, [paperId]: 'error' }));
      setErrorMessage(`提交任务失败：${error.message || '未知错误'}`);
    }
  };

  const viewPaper = (paperId: string) => {
    navigate(`/papers/${paperId}`);
  };

  // 重命名论文
  const handleRenamePaper = async (paperId: string, newTitle: string) => {
    try {
      const updatedPaper = await paperAPI.update(paperId, { title: newTitle });
      setPapers(prevPapers =>
        prevPapers.map(p => p.id === paperId ? updatedPaper : p)
      );
    } catch (error: any) {
      console.error('重命名失败:', error);
      setErrorMessage(error.message || '重命名失败，请稍后重试');
      throw error;
    }
  };

  // 删除论文
  const handleDeletePaper = async (paperId: string) => {
    try {
      await paperAPI.delete(paperId);
      setPapers(prevPapers => prevPapers.filter(p => p.id !== paperId));
      // 清理相关状态
      setPaperStates(prev => {
        const newStates = { ...prev };
        delete newStates[paperId];
        return newStates;
      });
      setPaperProgress(prev => {
        const newProgress = { ...prev };
        delete newProgress[paperId];
        return newProgress;
      });
    } catch (error: any) {
      console.error('删除失败:', error);
      setErrorMessage(error.message || '删除失败，请稍后重试');
      throw error;
    }
  };

  if (!workspace) {
    return (
      <div className="min-h-screen bg-dark-base flex items-center justify-center">
        <Loader2 className="w-6 h-6 text-zinc-500 animate-spin" />
      </div>
    );
  }

  const getButtonContent = (paperId: string) => {
    const state = paperStates[paperId];
    const progress = paperProgress[paperId] || 0;

    switch (state) {
      case 'parsing':
        return (
          <>
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
            <span>解析中 ({progress}%)</span>
          </>
        );
      case 'ready':
        return (
          <>
            <Eye className="w-3.5 h-3.5" />
            <span>查看</span>
          </>
        );
      case 'error':
        return (
          <>
            <AlertCircle className="w-3.5 h-3.5" />
            <span>重试</span>
          </>
        );
      default:
        return (
          <>
            <span>生成思维导图</span>
            {getCost('mindmap') && <PhotonBadge cost={getCost('mindmap')!} />}
          </>
        );
    }
  };

  const getButtonClassName = (paperId: string) => {
    const state = paperStates[paperId];
    const base = "flex items-center gap-1.5 text-xs font-medium transition-all duration-200";

    switch (state) {
      case 'parsing':
        return `${base} text-accent-blue`;
      case 'ready':
        return `${base} text-emerald-400 hover:text-emerald-300`;
      case 'error':
        return `${base} text-red-400 hover:text-red-300`;
      default:
        return `${base} text-zinc-500 hover:text-zinc-300`;
    }
  };

  const handlePaperClick = (paperId: string) => {
    const state = paperStates[paperId];
    const paper = papers.find(p => p.id === paperId);

    if (paper && paper.has_pdf === false) {
      return;
    }

    if (state === 'ready') {
      viewPaper(paperId);
    } else if (state === 'parsing') {
      return;
    } else {
      generateMindmap(paperId);
    }
  };

  // PDF Source Badge - Premium Dark Theme
  const PdfSourceBadge = ({ paper }: { paper: Paper }) => {
    if (!paper.has_pdf) {
      return (
        <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-zinc-800/50 text-zinc-500 text-xs">
          <FileX className="w-3 h-3" />
          <span>无 PDF</span>
        </div>
      );
    }
    if (paper.pdf_source_type === 'local') {
      return (
        <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-xs border border-emerald-500/20">
          <FileText className="w-3 h-3" />
          <span>本地</span>
        </div>
      );
    }
    return (
      <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-accent-blue/10 text-accent-blue text-xs border border-accent-blue/20">
        <Link2 className="w-3 h-3" />
        <span>在线</span>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-dark-base">
      {/* Premium Navigation Bar */}
      <nav className="bg-dark-surface/80 backdrop-blur-xl border-b border-dark-border-subtle sticky top-0 z-50">
        <div className="px-6 h-14 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/workspaces')}
              className="p-2 -ml-2 text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover rounded-lg transition-all duration-200"
            >
              <ArrowLeft className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-accent-blue to-accent-purple flex items-center justify-center">
                <span className="text-white text-sm font-semibold">{workspace.name.charAt(0).toUpperCase()}</span>
              </div>
              <div>
                <h1 className="text-sm font-semibold text-zinc-100">{workspace.name}</h1>
                <p className="text-xs text-zinc-500">{papers.length} 篇论文</p>
              </div>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="flex items-center gap-2">
            {/* Help Button */}
            <button
              onClick={handleStartTour}
              className="p-2 text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover rounded-lg transition-all duration-200"
              title="查看引导"
            >
              <HelpCircle className="w-5 h-5" />
            </button>

            {/* Upload Button */}
            <button
              onClick={() => setIsUploadModalOpen(true)}
              data-tour="upload-btn"
              className="flex items-center gap-2 px-3 py-1.5 bg-dark-elevated hover:bg-dark-hover border border-dark-border-subtle rounded-lg transition-all duration-200 group"
            >
              <Upload className="w-4 h-4 text-zinc-500 group-hover:text-accent-blue transition-colors" />
              <span className="text-sm text-zinc-400 group-hover:text-zinc-300 hidden sm:inline">上传</span>
            </button>
          </div>
        </div>
      </nav>

      {/* Error Message - Floating */}
      {errorMessage && (
        <div className="fixed top-20 left-1/2 -translate-x-1/2 z-50 max-w-lg w-full mx-4">
          <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-4 flex items-start gap-3 backdrop-blur-xl shadow-dark-lg">
            <AlertCircle className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
            <p className="text-sm text-zinc-300 flex-1">{errorMessage}</p>
            <button
              onClick={() => setErrorMessage('')}
              className="text-zinc-500 hover:text-zinc-300 transition-colors"
            >
              ✕
            </button>
          </div>
        </div>
      )}

      {/* Two-Panel Layout - Premium Design */}
      <div className="flex flex-col lg:flex-row h-[calc(100vh-56px)]">

        {/* Left Panel - Saved Papers (50% on desktop) */}
        <div className="lg:w-1/2 xl:w-[55%] bg-dark-surface border-r border-dark-border-subtle flex flex-col" data-tour="papers-list">

          {/* Mobile Toggle Header */}
          <button
            onClick={() => setIsSavedPapersExpanded(!isSavedPapersExpanded)}
            className="lg:hidden flex items-center justify-between px-5 py-4 border-b border-dark-border-subtle"
          >
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-accent-blue" />
              <span className="text-sm font-medium text-zinc-300">
                已保存论文
              </span>
              <span className="text-xs text-zinc-500 bg-dark-elevated px-2 py-0.5 rounded-full">
                {papers.length}
              </span>
            </div>
            {isSavedPapersExpanded ? (
              <ChevronUp className="w-4 h-4 text-zinc-500" />
            ) : (
              <ChevronDown className="w-4 h-4 text-zinc-500" />
            )}
          </button>

          {/* Desktop Header */}
          <div className="hidden lg:flex items-center justify-between px-6 py-4 border-b border-dark-border-subtle bg-dark-surface/50">
            <div className="flex items-center gap-3">
              <div className="w-2 h-2 rounded-full bg-accent-blue" />
              <h2 className="text-sm font-medium text-zinc-300">已保存论文</h2>
              <span className="text-xs text-zinc-500 bg-dark-elevated px-2 py-0.5 rounded-full">
                {papers.length}
              </span>
            </div>
          </div>

          {/* Papers List - Premium Cards */}
          <div className={`${isSavedPapersExpanded ? 'block' : 'hidden'} lg:block flex-1 overflow-y-auto`}>
            <div className="p-4 lg:p-5 space-y-3">
              {papers.length === 0 ? (
                <div className="rounded-xl border border-dashed border-dark-border-default bg-dark-base/50 p-10 text-center">
                  <div className="w-12 h-12 rounded-xl bg-dark-elevated mx-auto mb-4 flex items-center justify-center">
                    <Search className="w-5 h-5 text-zinc-600" />
                  </div>
                  <p className="text-sm text-zinc-500 mb-1">还没有保存任何论文</p>
                  <p className="text-xs text-zinc-600">搜索或上传PDF文件开始</p>
                </div>
              ) : (
                papers.map((paper) => {
                  const state = paperStates[paper.id];
                  const hasPdf = paper.has_pdf !== false;

                  return (
                    <div
                      key={paper.id}
                      className={`group bg-dark-elevated rounded-xl border border-dark-border-subtle p-4 transition-all duration-300 ${
                        !hasPdf ? 'opacity-50 cursor-not-allowed' :
                        state === 'parsing' ? 'opacity-80 cursor-wait' :
                        'cursor-pointer hover:bg-dark-hover hover:border-dark-border-default hover:shadow-dark-md hover:-translate-y-0.5'
                      }`}
                      onClick={() => handlePaperClick(paper.id)}
                    >
                      {/* Title with Action Menu */}
                      <div className="flex items-start justify-between gap-2 mb-2">
                        <h3 className="text-sm font-medium text-zinc-200 leading-relaxed line-clamp-2 group-hover:text-zinc-100 transition-colors flex-1">
                          {paper.title}
                        </h3>
                        <PaperActionMenu
                          paperId={paper.id}
                          paperTitle={paper.title}
                          onRename={handleRenamePaper}
                          onDelete={handleDeletePaper}
                        />
                      </div>

                      {/* Authors & Year */}
                      {(paper.authors || paper.publication_year) && (
                        <div className="flex items-center gap-2 text-xs text-zinc-500 mb-2">
                          {paper.authors && paper.authors.length > 0 && (
                            <span className="truncate max-w-[200px]">
                              {typeof paper.authors[0] === 'string'
                                ? paper.authors[0]
                                : (paper.authors[0] as any)?.name}
                              {paper.authors.length > 1 && ` 等`}
                            </span>
                          )}
                          {paper.publication_year && (
                            <>
                              <span className="text-zinc-700">·</span>
                              <span>{paper.publication_year}</span>
                            </>
                          )}
                        </div>
                      )}

                      {/* Abstract */}
                      <p className="text-xs text-zinc-500 line-clamp-2 leading-relaxed mb-3">
                        {paper.abstract || '暂无摘要'}
                      </p>

                      {/* Footer */}
                      <div className="flex items-center justify-between pt-3 border-t border-dark-border-subtle">
                        {hasPdf ? (
                          <div className={getButtonClassName(paper.id)}>
                            {getButtonContent(paper.id)}
                          </div>
                        ) : (
                          <div className="flex items-center gap-1.5 text-xs text-zinc-600">
                            <AlertCircle className="w-3.5 h-3.5" />
                            <span>无法解析</span>
                          </div>
                        )}
                        <PdfSourceBadge paper={paper} />
                      </div>

                      {/* Parsing Progress */}
                      {state === 'parsing' && (
                        <div className="mt-3 pt-3 border-t border-dark-border-subtle">
                          <div className="h-1 bg-dark-base rounded-full overflow-hidden">
                            <div
                              className="h-full bg-gradient-to-r from-accent-blue to-accent-purple rounded-full transition-all duration-300"
                              style={{ width: `${paperProgress[paper.id] || 0}%` }}
                            />
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>

        {/* Right Panel - Search & Results */}
        <div className="flex-1 bg-dark-base overflow-y-auto">
          <div className="p-4 lg:p-6 space-y-6">

            {/* Search Section - Premium Card */}
            <div className="bg-dark-surface rounded-xl border border-dark-border-subtle p-5">
              <StructuredSearchForm
                onSearch={handleSearch}
                searching={searching}
                searchCost={getCost('search') ?? undefined}
              />

              {/* Search Progress */}
              {searching && taskStatus && (
                <div className="mt-5 pt-5 border-t border-dark-border-subtle">
                  <SearchProgressIndicator status={taskStatus} />
                </div>
              )}
            </div>

            {/* Search Results */}
            {searchPerformed && (
              <div>
                <div className="flex items-center gap-3 mb-4">
                  <div className="w-1.5 h-1.5 rounded-full bg-accent-purple" />
                  <h2 className="text-sm font-medium text-zinc-400">
                    检索结果
                  </h2>
                  {totalSearchResults > 0 && (
                    <span className="text-xs text-zinc-600 bg-dark-elevated px-2 py-0.5 rounded-full">
                      {totalSearchResults} 篇
                    </span>
                  )}
                </div>

                {searchResults.length > 0 ? (
                  <div className="space-y-3">
                    {searchResults.map((paper, index) => {
                      const inWorkspace = isPaperInWorkspace(paper);
                      const justAdded = paper.id ? addedPaperIds.has(paper.id) : false;
                      return (
                        <EnhancedSearchResultCard
                          key={paper.id || index}
                          paper={paper}
                          onAddToWorkspace={savePaper}
                          isAdded={justAdded}
                          isInWorkspace={inWorkspace}
                        />
                      );
                    })}
                  </div>
                ) : !searching ? (
                  <div className="rounded-xl border border-dashed border-dark-border-default bg-dark-surface/50 p-10 text-center">
                    <p className="text-sm text-zinc-500">
                      未找到与 "<span className="text-zinc-400">{lastSearchQuery}</span>" 相关的论文
                    </p>
                  </div>
                ) : null}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Upload Modal */}
      {workspace && (
        <FileUploadModal
          isOpen={isUploadModalOpen}
          onClose={() => setIsUploadModalOpen(false)}
          workspaceId={workspace.id}
          onUploadComplete={() => {
            loadPapers();
          }}
          onError={(message) => {
            setErrorMessage(message);
            setTimeout(() => setErrorMessage(''), 5000);
          }}
        />
      )}
    </div>
  );
}
