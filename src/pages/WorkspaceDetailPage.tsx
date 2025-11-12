import { useEffect, useState, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Search, ArrowLeft, Save, ExternalLink, Award, Loader2, Eye, AlertCircle, ChevronLeft, ChevronRight, Upload } from 'lucide-react';
import { workspaceAPI, paperAPI, mindmapAPI, Workspace, Paper } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import FileUploadModal from '../components/FileUploadModal';

const PAPERS_PER_PAGE = 10;

export default function WorkspaceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [papers, setPapers] = useState<Paper[]>([]);
  const [paperStates, setPaperStates] = useState<Record<string, 'idle' | 'parsing' | 'ready' | 'error'>>({});
  const [paperProgress, setPaperProgress] = useState<Record<string, number>>({});
  
  // Search and pagination state
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [query, setQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [totalSearchResults, setTotalSearchResults] = useState(0);
  const [searchPerformed, setSearchPerformed] = useState(false);

  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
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

  const handleSearch = async (page = 1) => {
    const queryToSearch = query.trim();
    if (!queryToSearch) return;

    setSearching(true);
    setErrorMessage('');
    setCurrentPage(page);
    setSearchPerformed(true);
    
    try {
      const result = await paperAPI.search(
        queryToSearch, 
        PAPERS_PER_PAGE,
        (page - 1) * PAPERS_PER_PAGE
      );

      setSearchResults(result.data?.papers || []);
      setTotalSearchResults(result.data?.papers?.length || 0);
    } catch (error: any) {
      console.error('Search error:', error);
      setErrorMessage(error.message || '搜索失败，请稍后重试');
      setSearchResults([]);
      setTotalSearchResults(0);
    } finally {
      setSearching(false);
    }
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    handleSearch(1);
  };

  const savePaper = async (paper: any) => {
    try {
      const data = await paperAPI.create({
        workspace_id: id!,
        semantic_scholar_id: paper.semantic_scholar_id,
        title: paper.title,
        authors: paper.authors,
        abstract: paper.abstract,
        publication_year: paper.publication_year,
        venue: paper.venue,
        citation_count: paper.citation_count,
        pdf_url: paper.effective_pdf_url,
      });

      setPapers([data, ...papers]);
      setPaperStates({ ...paperStates, [data.id]: 'idle' });
      setSearchResults(searchResults.filter(p => p.semantic_scholar_id !== paper.semantic_scholar_id));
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
        return <span>生成思维导图</span>;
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
    
    if (state === 'ready') {
      viewPaper(paperId);
    } else if (state === 'parsing') {
      return;
    } else {
      generateMindmap(paperId);
    }
  };

  const totalPages = Math.ceil(totalSearchResults / PAPERS_PER_PAGE);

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
                  className="absolute right-2 top-1/2 -translate-y-1/2 px-6 py-2 bg-primary-500 text-white rounded-md text-small font-medium hover:bg-primary-600 disabled:opacity-50"
                >
                  {searching ? '搜索中...' : '搜索'}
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
                
                return (
                  <div
                    key={paper.id}
                    className={`bg-white rounded-lg shadow-sm border border-neutral-200 p-6 transition-all ${
                      state === 'parsing' ? 'cursor-wait opacity-75' : 'cursor-pointer hover:shadow-md'
                    }`}
                    onClick={() => handlePaperClick(paper.id)}
                  >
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
                    <p className="text-small text-neutral-700 line-clamp-2 mb-4">
                      {paper.abstract || '无摘要'}
                    </p>
                    <div className={getButtonClassName(paper.id)}>
                      {getButtonContent(paper.id)}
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
            {searching ? (
              <div className="text-center py-12">
                <Loader2 className="w-8 h-8 text-neutral-400 animate-spin mx-auto" />
                <p className="mt-4 text-body text-neutral-500">正在检索中...</p>
              </div>
            ) : searchResults.length > 0 ? (
              <div className="space-y-4">
                {searchResults.map((paper) => (
                  <div
                    key={paper.semantic_scholar_id}
                    className="bg-white rounded-lg shadow-sm border border-neutral-200 p-8 hover:shadow-md transition-shadow"
                  >
                    <div className="flex items-start justify-between mb-4">
                      <h3 className="text-title-s font-semibold text-neutral-900 flex-1 pr-4 line-clamp-2">
                        {paper.title}
                      </h3>
                      <div className="flex items-center space-x-1 bg-primary-500 text-white px-3 py-1 rounded-full shrink-0">
                        <Award className="w-4 h-4" />
                        <span className="text-caption font-semibold">{paper.importance_score}</span>
                      </div>
                    </div>

                    <div className="flex items-center space-x-4 text-caption text-neutral-500 mb-4">
                      <span>{paper.authors?.slice(0, 3).map((a: any) => a.name).join(', ')}</span>
                      <span>•</span>
                      <span>{paper.publication_info?.venue || 'Unknown'}</span>
                      <span>•</span>
                      <span>{paper.publication_info?.year || 'N/A'}</span>
                      <span>•</span>
                      <span>{paper.citation_count} 引用</span>
                    </div>

                    <p className="text-body text-neutral-700 mb-6 line-clamp-3 leading-loose">
                      {paper.abstract || '无摘要'}
                    </p>

                    <div className="flex items-center space-x-4">
                      <button
                        onClick={() => savePaper(paper)}
                        className="flex items-center space-x-2 px-6 py-2 bg-primary-500 text-white rounded-md text-small font-medium hover:bg-primary-600"
                      >
                        <Save className="w-4 h-4" />
                        <span>保存到工作区</span>
                      </button>
                      {paper.effective_pdf_url && (
                        <a
                          href={paper.effective_pdf_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex items-center space-x-2 px-6 py-2 border border-neutral-200 text-neutral-700 rounded-md text-small font-medium hover:bg-neutral-50"
                        >
                          <ExternalLink className="w-4 h-4" />
                          <span>查看原文</span>
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="bg-white rounded-lg border-2 border-dashed border-neutral-200 p-12 text-center">
                <p className="text-body text-neutral-500">
                  未找到与 "{query}" 相关的论文
                </p>
              </div>
            )}

            {totalPages > 1 && (
              <div className="mt-8 flex items-center justify-center space-x-4">
                <button
                  onClick={() => handleSearch(currentPage - 1)}
                  disabled={currentPage === 1 || searching}
                  className="flex items-center space-x-2 px-4 py-2 border border-neutral-200 text-neutral-700 rounded-md text-small font-medium hover:bg-neutral-50 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <ChevronLeft className="w-4 h-4" />
                  <span>上一页</span>
                </button>
                <span className="text-small text-neutral-500">
                  第 {currentPage} 页 / 共 {totalPages} 页
                </span>
                <button
                  onClick={() => handleSearch(currentPage + 1)}
                  disabled={currentPage >= totalPages || searching}
                  className="flex items-center space-x-2 px-4 py-2 border border-neutral-200 text-neutral-700 rounded-md text-small font-medium hover:bg-neutral-50 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <span>下一页</span>
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            )}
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