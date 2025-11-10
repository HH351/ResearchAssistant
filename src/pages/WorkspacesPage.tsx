import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Plus, Folder, FileText, Lightbulb, LogOut } from 'lucide-react';
import { workspaceAPI, paperAPI, ideaAPI, Workspace } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';

export default function WorkspacesPage() {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [workspaceStats, setWorkspaceStats] = useState<Record<string, { paperCount: number; ideaCount: number }>>({});
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [newWorkspace, setNewWorkspace] = useState({ name: '', description: '' });
  
  const { user, signOut } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (user) {
      loadWorkspaces();
    }
  }, [user]);

  const loadWorkspaces = async () => {
    try {
      const data = await workspaceAPI.list();
      // 按更新时间降序排序
      const sortedData = data.sort((a, b) => 
        new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
      );
      setWorkspaces(sortedData);
      
      // 加载每个工作空间的统计数据
      if (sortedData.length > 0) {
        await loadWorkspaceStats(sortedData);
      }
    } catch (error) {
      console.error('Error loading workspaces:', error);
    } finally {
      setLoading(false);
    }
  };

  const loadWorkspaceStats = async (workspaceList: Workspace[]) => {
    const stats: Record<string, { paperCount: number; ideaCount: number }> = {};
    
    for (const workspace of workspaceList) {
      try {
        // 查询论文数量
        const papersResult = await paperAPI.listByWorkspace(workspace.id);
        const paperCount = papersResult.data?.length || 0;
        
        // 查询Idea数量
        const ideas = await ideaAPI.listCards(workspace.id);
        const ideaCount = ideas?.length || 0;
        
        stats[workspace.id] = {
          paperCount,
          ideaCount
        };
      } catch (error) {
        console.error(`Error loading stats for workspace ${workspace.id}:`, error);
        stats[workspace.id] = { paperCount: 0, ideaCount: 0 };
      }
    }
    
    setWorkspaceStats(stats);
  };

  const createWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const data = await workspaceAPI.create({
        name: newWorkspace.name,
        description: newWorkspace.description,
      });

      setWorkspaces([data, ...workspaces]);
      // 初始化新工作空间的统计数据
      setWorkspaceStats({
        ...workspaceStats,
        [data.id]: { paperCount: 0, ideaCount: 0 }
      });
      setShowCreate(false);
      setNewWorkspace({ name: '', description: '' });
    } catch (error) {
      console.error('Error creating workspace:', error);
    }
  };

  const handleSignOut = async () => {
    await signOut();
    // 不再需要重定向，用户可以继续使用应用
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-body text-neutral-700">加载中...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-neutral-50">
      {/* 导航栏 */}
      <nav className="bg-white/90 backdrop-blur-md border-b border-neutral-200 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <Folder className="w-8 h-8 text-primary-500" />
            <span className="text-body font-semibold text-neutral-900">科研助手</span>
          </div>
          <button
            onClick={handleSignOut}
            className="flex items-center space-x-2 text-small text-neutral-700 hover:text-neutral-900"
          >
            <LogOut className="w-4 h-4" />
            <span>退出登录</span>
          </button>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-6 py-16">
        {/* 欢迎区 */}
        <div className="mb-16">
          <h1 className="text-title-l font-bold text-neutral-900 mb-4">
            欢迎回来，研究者
          </h1>
          <p className="text-body-l text-neutral-700 leading-loose max-w-2xl">
            探索前沿文献，通过思维导图深度阅读，与AI协作孵化创新Idea
          </p>
        </div>

        {/* 工作区网格 */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {/* 创建新工作区卡片 */}
          <button
            onClick={() => setShowCreate(true)}
            className="bg-white border-2 border-dashed border-neutral-200 rounded-lg p-8 hover:border-primary-500 hover:shadow-md transition-all duration-250 flex flex-col items-center justify-center min-h-[200px] group"
          >
            <Plus className="w-12 h-12 text-neutral-500 group-hover:text-primary-500 mb-4" />
            <span className="text-body font-medium text-neutral-700 group-hover:text-neutral-900">
              创建新工作区
            </span>
          </button>

          {/* 已有工作区 */}
          {workspaces.map((workspace) => (
            <Link
              key={workspace.id}
              to={`/workspaces/${workspace.id}`}
              className="bg-white rounded-lg shadow-sm hover:shadow-md transition-all duration-250 p-8 border border-neutral-200 hover:-translate-y-1 group"
            >
              <div className="flex items-start justify-between mb-4">
                <Folder className="w-10 h-10 text-primary-500" />
                <div className="text-caption text-neutral-500">
                  {new Date(workspace.updated_at).toLocaleDateString('zh-CN')}
                </div>
              </div>
              <h3 className="text-title-s font-semibold text-neutral-900 mb-2 line-clamp-2">
                {workspace.name}
              </h3>
              {workspace.description && (
                <p className="text-small text-neutral-700 mb-4 line-clamp-2">
                  {workspace.description}
                </p>
              )}
              <div className="flex items-center space-x-6 text-caption text-neutral-500 mt-auto">
                <div className="flex items-center space-x-1">
                  <FileText className="w-4 h-4" />
                  <span>{workspaceStats[workspace.id]?.paperCount || 0} 论文</span>
                </div>
                <div className="flex items-center space-x-1">
                  <Lightbulb className="w-4 h-4" />
                  <span>{workspaceStats[workspace.id]?.ideaCount || 0} Idea</span>
                </div>
              </div>
            </Link>
          ))}
        </div>

        {/* 空状态 */}
        {workspaces.length === 0 && !showCreate && (
          <div className="text-center py-16">
            <Folder className="w-24 h-24 text-neutral-300 mx-auto mb-6" />
            <h3 className="text-title-s font-semibold text-neutral-900 mb-2">
              开始您的第一个研究项目
            </h3>
            <p className="text-body text-neutral-700 mb-6">
              创建工作区来组织您的论文和研究灵感
            </p>
          </div>
        )}
      </div>

      {/* 创建工作区模态框 */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/30 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl shadow-lg p-8 w-full max-w-md">
            <h2 className="text-title-s font-semibold text-neutral-900 mb-6">
              创建新工作区
            </h2>
            <form onSubmit={createWorkspace} className="space-y-6">
              <div>
                <label className="block text-small font-medium text-neutral-900 mb-2">
                  工作区名称
                </label>
                <input
                  type="text"
                  value={newWorkspace.name}
                  onChange={(e) => setNewWorkspace({ ...newWorkspace, name: e.target.value })}
                  placeholder="例如：图像去雾研究"
                  className="w-full px-4 py-3 border border-neutral-200 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500"
                  required
                />
              </div>
              <div>
                <label className="block text-small font-medium text-neutral-900 mb-2">
                  描述（可选）
                </label>
                <textarea
                  value={newWorkspace.description}
                  onChange={(e) => setNewWorkspace({ ...newWorkspace, description: e.target.value })}
                  placeholder="描述这个研究项目的目标和方向"
                  className="w-full px-4 py-3 border border-neutral-200 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500 h-24 resize-none"
                />
              </div>
              <div className="flex space-x-4">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="flex-1 px-6 py-3 border border-neutral-200 rounded-md text-small font-medium text-neutral-700 hover:bg-neutral-50"
                >
                  取消
                </button>
                <button
                  type="submit"
                  className="flex-1 px-6 py-3 bg-primary-500 text-white rounded-md text-small font-medium hover:bg-primary-600"
                >
                  创建
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}