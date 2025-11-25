import { useEffect, useState, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Search, ArrowLeft, Loader2, Eye, AlertCircle, Upload, FileText, Link2, FileX } from 'lucide-react';
import { workspaceAPI, paperAPI, mindmapAPI, searchAPI, Workspace, Paper, TaskStatus } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import FileUploadModal from '../components/FileUploadModal';
import SearchProgressIndicator from '../components/SearchProgressIndicator';
import EnhancedSearchResultCard from '../components/EnhancedSearchResultCard';
import { PhotonBadge } from '../components/PhotonBadge';
import { usePaymentConfig } from '../hooks/usePaymentConfig';

export default function WorkspaceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { getCost } = usePaymentConfig();
  
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [papers, setPapers] = useState<Paper[]>([]);
  const [paperStates, setPaperStates] = useState<Record<string, 'idle' | 'parsing' | 'ready' | 'error'>>({});
  const [paperProgress, setPaperProgress] = useState<Record<string, number>>({});
  
  // Search state
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [query, setQuery] = useState('');
  const [totalSearchResults, setTotalSearchResults] = useState(0);
  const [searchPerformed, setSearchPerformed] = useState(false);

  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [taskStatus, setTaskStatus] = useState<TaskStatus | undefined>(undefined);
  const [errorMessage, setErrorMessage] = useState<string>('');
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);

  useEffect(() => {
    if (id && user) {
      loadWorkspace();
      loadPapers();
    }
  }, [id, user]);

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
      // 按创建时间降序排序
      const sortedData = data.sort((a, b) => 
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
      );
      setPapers(sortedData);
      
      if (sortedData.length > 0) {
        await checkMindmapStatus(sortedData);
      }
    } catch (error) {
      console.error('Error loading papers:', error);
    } finally {
      setLoading(false);
    }
  };

  const checkMindmapStatus = async (papersList: Paper[]) => {
    const states: Record<string, 'idle' | 'parsing' | 'ready' | 'error'> = {};
    
    for (const paper of papersList) {
      try {
        const nodes = await mindmapAPI.getNodes(paper.id);
        
        if (nodes && nodes.length > 0) {
          states[paper.id] = 'ready';
        } else {
          states[paper.id] = 'idle';
        }
      } catch {
        states[paper.id] = 'idle';
      }
    }
    
    setPaperStates(states);
  };

  const handleSearch = async () => {
    const queryToSearch = query.trim();
    if (!queryToSearch) return;

    setSearching(true);
    setErrorMessage('');
    setSearchPerformed(true);
    setSearchResults([]);

    try {
      // 创建异步搜索任务，获取task_id
      const createResponse = await searchAPI.createTask(queryToSearch, 10, id);
      const taskId = createResponse.task_id;

      console.log(`搜索任务已创建: ${taskId}`);

      // 开始轮询任务进度
      const pollInterval = 1000; // 1秒轮询一次
      const maxPolls = 120; // 最多轮询2分钟 (1s * 120 = 120s)
      let pollCount = 0;

      const pollProgress = async (): Promise<void> => {
        try {
          pollCount++;

          // 查询任务状态和进度
          const status = await searchAPI.getTaskStatus(taskId);

          console.log(`任务进度: ${status.status} - ${status.progress?.overall_percent || 0}%`);

          // 更新真实的后端进度到UI
          setTaskStatus(status);

          // 检查任务是否完成
          if (status.status === 'completed') {
            // 任务完成，提取结果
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

            // 延迟重置searching状态，以便用户能看到完成状态
            setTimeout(() => setSearching(false), 1000);
            return;
          }

          // 检查任务是否失败
          if (status.status === 'failed') {
            const errorMsg = status.error || '搜索失败，请重试';
            console.error('搜索任务失败:', errorMsg);
            setErrorMessage(errorMsg);
            setSearchResults([]);
            setTotalSearchResults(0);
            setSearching(false);
            return;
          }

          // 检查是否超时
          if (pollCount >= maxPolls) {
            console.error('搜索任务超时');
            setErrorMessage('搜索超时，请重试或尝试简化查询');
            setSearchResults([]);
            setTotalSearchResults(0);
            setSearching(false);
            return;
          }

          // 继续轮询
          setTimeout(pollProgress, pollInterval);
        } catch (error: any) {
          console.error('轮询任务状态失败:', error);
          setErrorMessage(error.message || '获取搜索进度失败');
          setSearchResults([]);
          setTotalSearchResults(0);
          setSearching(false);
        }
      };

      // 开始第一次轮询
      setTimeout(pollProgress, pollInterval);

    } catch (error: any) {
      console.error('创建搜索任务失败:', error);
      setErrorMessage(error.message || '创建搜索任务失败，请稍后重试');
      setSearchResults([]);
      setTotalSearchResults(0);
      setSearching(false);

      // 设置失败状态
      setTaskStatus({
        task_id: '',
        status: 'failed',
        error: error.message || '搜索失败',
      });
    }
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    handleSearch();
  };

  // 已添加到工作空间的论文ID集合（本次会话中添加的）
  const [addedPaperIds, setAddedPaperIds] = useState<Set<string>>(new Set());

  // 检查论文是否已存在于工作空间
  const isPaperInWorkspace = (searchPaper: any): boolean => {
    // 通过 semantic_scholar_id 或 id 匹配
    const searchId = searchPaper.semantic_scholar_id || searchPaper.id;
    if (searchId) {
      const exists = papers.some(p =>
        p.semantic_scholar_id === searchId ||
        p.semantic_scholar_id === searchPaper.id
      );
      if (exists) return true;
    }
    // 通过标题匹配（忽略大小写）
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
      // 保留搜索结果，标记已添加的论文
      if (paper.id) {
        setAddedPaperIds(prev => new Set(prev).add(paper.id));
      }
    } catch (error) {
      console.error('Error saving paper:', error);
      setErrorMessage('保存论文失败，请稍后重试');
    }
  };

  const generateMindmap = async (paperId: string) => {
    try {
      const paper = papers.find(p => p.id === paperId);
      if (!paper || !paper.effective_pdf_url) {
        setErrorMessage('论文PDF链接不可用');
        return;
      }

      setPaperStates({ ...paperStates, [paperId]: 'parsing' });
      setPaperProgress({ ...paperProgress, [paperId]: 0 });
      setErrorMessage('');

      // 提交任务，获取task_id
      const parseResult = await mindmapAPI.parse(paperId, paper.effective_pdf_url);
      const taskId = parseResult.data.task_id;

      // 开始轮询进度
      const pollInterval = 2000; // 2秒轮询一次
      const maxPolls = 150; // 最多轮询5分钟 (2s * 150 = 300s)
      let pollCount = 0;

      const pollProgress = async (): Promise<void> => {
        try {
          pollCount++;

          // 查询进度
          const progressResult = await mindmapAPI.getProgress(taskId);
          const { status, progress } = progressResult.data;

          console.log(`任务进度: ${status} - ${progress}%`);

          // 更新进度显示
          setPaperProgress(prev => ({ ...prev, [paperId]: progress }));

          if (status === 'completed') {
            // 任务完成，保存结果到数据库
            await mindmapAPI.complete(taskId, paperId);

            setPaperStates(prev => ({ ...prev, [paperId]: 'ready' }));
            setPaperProgress(prev => ({ ...prev, [paperId]: 100 }));
            setErrorMessage('');

            setTimeout(() => {
              navigate(`/papers/${paperId}`);
            }, 500);

            return;
          } else if (status === 'failed') {
            // 任务失败
            throw new Error('思维导图生成失败');
          } else if (pollCount >= maxPolls) {
            // 超时
            throw new Error('思维导图生成超时，请稍后刷新页面查看');
          } else {
            // 继续轮询
            setTimeout(() => pollProgress(), pollInterval);
          }
        } catch (error: any) {
          console.error('轮询进度错误:', error);
          setPaperStates(prev => ({ ...prev, [paperId]: 'error' }));
          setPaperProgress(prev => ({ ...prev, [paperId]: 0 }));
          setErrorMessage(`思维导图生成失败：${error.message || '未知错误'}`);
        }
      };

      // 开始第一次轮询
      setTimeout(() => pollProgress(), pollInterval);

    } catch (error: any) {
      console.error('Error generating mindmap:', error);
      setPaperStates({ ...paperStates, [paperId]: 'error' });
      setErrorMessage(`提交任务失败：${error.message || '未知错误'}`);
    }
  };

  const viewPaper = (paperId: string) => {
    navigate(`/papers/${paperId}`);
  };

  if (!workspace) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-body text-neutral-700">加载中...</div>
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
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>解析中 ({progress}%)</span>
          </>
        );
      case 'ready':
        return (
          <>
            <Eye className="w-4 h-4" />
            <span>查看思维导图</span>
          </>
        );
      case 'error':
        return (
          <>
            <AlertCircle className="w-4 h-4" />
            <span>重新解析</span>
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
    const base = "flex items-center gap-2 text-caption font-medium transition-all";
    
    switch (state) {
      case 'parsing':
        return `${base} text-blue-600`;
      case 'ready':
        return `${base} text-emerald-600 hover:text-emerald-700`;
      case 'error':
        return `${base} text-red-600 hover:text-red-700`;
      default:
        return `${base} text-neutral-500`;
    }
  };

  const handlePaperClick = (paperId: string) => {
    const state = paperStates[paperId];
    const paper = papers.find(p => p.id === paperId);

    // 如果没有PDF，不执行任何操作
    if (paper && !paper.has_pdf) {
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

  // PDF 来源徽章组件 - 显示在卡片右下角
  const PdfSourceBadge = ({ paper }: { paper: Paper }) => {
    if (!paper.has_pdf) {
      return (
        <div
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-neutral-100 text-neutral-500 border border-neutral-200"
          title="无PDF来源"
        >
          <FileX className="w-3.5 h-3.5" />
          <span className="text-xs font-medium">无 PDF</span>
        </div>
      );
    }
    if (paper.pdf_source_type === 'local') {
      return (
        <div
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200"
          title="本地PDF文件"
        >
          <FileText className="w-3.5 h-3.5" />
          <span className="text-xs font-medium">本地文件</span>
        </div>
      );
    }
    return (
      <div
        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200"
        title="远程PDF链接"
      >
        <Link2 className="w-3.5 h-3.5" />
        <span className="text-xs font-medium">在线 PDF</span>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-neutral-50">
      <nav className="bg-white/90 backdrop-blur-md border-b border-neutral-200 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center space-x-6">
          <button
            onClick={() => navigate('/workspaces')}
            className="text-neutral-700 hover:text-neutral-900"
          >
            <ArrowLeft className="w-5 h-5" />
          </button>
          <div>
            <div className="text-caption text-neutral-500">工作区</div>
            <div className="text-small font-semibold text-neutral-900">{workspace.name}</div>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-6 py-12">
        {errorMessage && (
          <div className="mb-6 bg-red-50 border border-red-200 rounded-lg p-4 flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
            <div>
              <p className="text-small text-red-900">{errorMessage}</p>
            </div>
            <button
              onClick={() => setErrorMessage('')}
              className="ml-auto text-red-600 hover:text-red-700"
            >
              ✕
            </button>
          </div>
        )}

        <div className="mb-12">
          <div className="max-w-5xl flex items-center space-x-4">
            <form onSubmit={handleSearchSubmit} className="flex-1">
              <div className="relative">
                <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-neutral-500" />
                <input
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="例如：找最近6个月关于大语言模型代码生成的高引用论文"
                  className="w-full pl-12 pr-4 py-4 border-2 border-neutral-200 rounded-lg focus:outline-none focus:border-primary-500 text-body"
                />
                <button
                  type="submit"
                  disabled={searching}
                  className="absolute right-2 top-1/2 -translate-y-1/2 px-6 py-2 bg-primary-500 text-white rounded-md text-small font-medium hover:bg-primary-600 disabled:opacity-50 flex items-center gap-2"
                >
                  {searching ? '搜索中...' : '搜索'}
                  {getCost('search') && <PhotonBadge cost={getCost('search')!} />}
                </button>
              </div>
            </form>

            <button
              onClick={() => setIsUploadModalOpen(true)}
              className="flex items-center space-x-2 px-4 py-4 border-2 border-neutral-200 rounded-lg hover:border-primary-400 hover:text-primary-600 transition-colors group"
              title="上传PDF论文"
            >
              <Upload className="w-5 h-5 text-neutral-500 group-hover:text-primary-600" />
              <span className="text-body font-medium">上传</span>
            </button>
          </div>

          {/* 搜索进度指示器 */}
          {searching && taskStatus && (
            <div className="max-w-5xl mt-4">
              <SearchProgressIndicator status={taskStatus} />
            </div>
          )}
        </div>

        <div className="mb-12">
          <h2 className="text-title-s font-semibold text-neutral-900 mb-6">
            已保存论文（{papers.length}篇）
          </h2>
          {papers.length === 0 ? (
            <div className="bg-white rounded-lg border-2 border-dashed border-neutral-200 p-12 text-center">
              <p className="text-body text-neutral-500">
                使用上方搜索框检索论文，或上传PDF文件
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {papers.map((paper) => {
                const state = paperStates[paper.id];
                const hasPdf = paper.has_pdf !== false; // 默认兼容旧数据

                return (
                  <div
                    key={paper.id}
                    className={`bg-white rounded-lg shadow-sm border border-neutral-200 p-6 transition-all flex flex-col ${
                      !hasPdf ? 'cursor-not-allowed opacity-60' :
                      state === 'parsing' ? 'cursor-wait opacity-75' : 'cursor-pointer hover:shadow-md'
                    }`}
                    onClick={() => handlePaperClick(paper.id)}
                  >
                    {/* 标题区域 */}
                    <div className="flex items-start justify-between mb-3">
                      <h3 className="text-body-l font-semibold text-neutral-900 flex-1 line-clamp-2">
                        {paper.title}
                      </h3>
                      {paper.importance_score && (
                        <div className="bg-primary-100 text-primary-900 px-2 py-1 rounded text-caption ml-2 shrink-0">
                          {paper.importance_score}
                        </div>
                      )}
                    </div>

                    {/* 摘要 */}
                    <p className="text-small text-neutral-700 line-clamp-2 mb-4 flex-1">
                      {paper.abstract || '无摘要'}
                    </p>

                    {/* 底部区域：操作按钮 + PDF状态徽章 */}
                    <div className="flex items-center justify-between pt-2 border-t border-neutral-100">
                      {hasPdf ? (
                        <div className={getButtonClassName(paper.id)}>
                          {getButtonContent(paper.id)}
                        </div>
                      ) : (
                        <div className="flex items-center gap-2 text-caption text-neutral-400">
                          <AlertCircle className="w-4 h-4" />
                          <span>无法生成思维导图</span>
                        </div>
                      )}
                      <PdfSourceBadge paper={paper} />
                    </div>

                    {state === 'parsing' && (
                      <p className="text-xs text-neutral-500 mt-2">
                        解析需要2-5分钟，您可以继续浏览其他内容
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {searchPerformed && (
          <div>
            <h2 className="text-title-s font-semibold text-neutral-900 mb-6">
              检索结果 {totalSearchResults > 0 ? `(共 ${totalSearchResults} 篇)` : ''}
            </h2>
            {searchResults.length > 0 ? (
              <div className="space-y-4">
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
              <div className="bg-white rounded-lg border-2 border-dashed border-neutral-200 p-12 text-center">
                <p className="text-body text-neutral-500">
                  未找到与 "{query}" 相关的论文
                </p>
              </div>
            ) : null}
          </div>
        )}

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
    </div>
  );
}