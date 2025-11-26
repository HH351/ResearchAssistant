import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Plus, Folder, FileText, Lightbulb, LogOut, User } from 'lucide-react';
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
      <div className="min-h-screen bg-dark-base flex items-center justify-center">
        <div className="flex items-center gap-3">
          <div className="w-2 h-2 bg-accent-blue rounded-full animate-pulse" />
          <span className="text-sm text-zinc-500">加载中...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-dark-base">
      {/* Premium Navigation Bar */}
      <nav className="bg-dark-surface/80 backdrop-blur-xl border-b border-dark-border-subtle sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 h-14 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-accent-blue to-accent-purple flex items-center justify-center">
              <Folder className="w-4 h-4 text-white" />
            </div>
            <span className="text-sm font-semibold text-zinc-100">科研助手</span>
          </div>
          <div className="flex items-center gap-4">
            {/* User Info Badge */}
            {user && (
              <div className="flex items-center gap-2 px-3 py-1.5 bg-dark-elevated rounded-lg border border-dark-border-subtle">
                <User className="w-3.5 h-3.5 text-zinc-500" />
                <span className="text-xs text-zinc-400 font-mono">{user.user_id || user.email}</span>
              </div>
            )}
            <button
              onClick={handleSignOut}
              className="flex items-center gap-2 px-3 py-1.5 text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover rounded-lg transition-all duration-200"
            >
              <LogOut className="w-4 h-4" />
              <span className="text-sm hidden sm:inline">退出</span>
            </button>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-6 py-16">
        {/* Hero Welcome Section */}
        <div className="mb-16">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-1.5 h-1.5 rounded-full bg-accent-blue" />
            <span className="text-xs text-zinc-500 uppercase tracking-wider">Research Platform</span>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold text-zinc-100 mb-4 tracking-tight">
            欢迎回来
            {user && (
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-accent-blue to-accent-purple">
                ，研究者
              </span>
            )}
          </h1>
          <p className="text-lg text-zinc-500 leading-relaxed max-w-2xl">
            探索前沿文献，通过思维导图深度阅读，与AI协作孵化创新Idea
          </p>
        </div>

        {/* Workspace Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {/* Create New Workspace Card */}
          <button
            onClick={() => setShowCreate(true)}
            className="group bg-dark-surface border-2 border-dashed border-dark-border-subtle rounded-xl p-8 hover:border-accent-blue/50 hover:bg-dark-elevated transition-all duration-300 flex flex-col items-center justify-center min-h-[220px]"
          >
            <div className="w-14 h-14 rounded-2xl bg-dark-elevated group-hover:bg-dark-hover flex items-center justify-center mb-4 transition-all duration-300 group-hover:scale-110">
              <Plus className="w-6 h-6 text-zinc-600 group-hover:text-accent-blue transition-colors duration-300" />
            </div>
            <span className="text-sm font-medium text-zinc-500 group-hover:text-zinc-300 transition-colors">
              创建新工作区
            </span>
          </button>

          {/* Existing Workspaces */}
          {workspaces.map((workspace) => (
            <Link
              key={workspace.id}
              to={`/workspaces/${workspace.id}`}
              className="group bg-dark-surface rounded-xl border border-dark-border-subtle p-6 hover:bg-dark-elevated hover:border-dark-border-default hover:shadow-dark-lg hover:-translate-y-1 transition-all duration-300"
            >
              <div className="flex items-start justify-between mb-4">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-accent-blue/20 to-accent-purple/20 flex items-center justify-center group-hover:from-accent-blue/30 group-hover:to-accent-purple/30 transition-all duration-300">
                  <Folder className="w-5 h-5 text-accent-blue" />
                </div>
                <span className="text-xs text-zinc-600">
                  {new Date(workspace.updated_at).toLocaleDateString('zh-CN')}
                </span>
              </div>
              <h3 className="text-base font-semibold text-zinc-200 mb-2 line-clamp-2 group-hover:text-zinc-100 transition-colors">
                {workspace.name}
              </h3>
              {workspace.description && (
                <p className="text-sm text-zinc-500 mb-4 line-clamp-2 leading-relaxed">
                  {workspace.description}
                </p>
              )}
              <div className="flex items-center gap-5 text-xs text-zinc-600 mt-auto pt-4 border-t border-dark-border-subtle">
                <div className="flex items-center gap-1.5">
                  <FileText className="w-3.5 h-3.5" />
                  <span>{workspaceStats[workspace.id]?.paperCount || 0} 论文</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <Lightbulb className="w-3.5 h-3.5" />
                  <span>{workspaceStats[workspace.id]?.ideaCount || 0} Idea</span>
                </div>
              </div>
            </Link>
          ))}
        </div>

        {/* Empty State */}
        {workspaces.length === 0 && !showCreate && (
          <div className="text-center py-20">
            <div className="w-20 h-20 rounded-2xl bg-dark-surface mx-auto mb-6 flex items-center justify-center">
              <Folder className="w-10 h-10 text-zinc-700" />
            </div>
            <h3 className="text-xl font-semibold text-zinc-300 mb-2">
              开始您的第一个研究项目
            </h3>
            <p className="text-sm text-zinc-500 mb-8 max-w-md mx-auto">
              创建工作区来组织您的论文和研究灵感
            </p>
            <button
              onClick={() => setShowCreate(true)}
              className="inline-flex items-center gap-2 px-5 py-2.5 bg-accent-blue hover:bg-accent-blue/90 text-white rounded-lg text-sm font-medium transition-all duration-200 shadow-glow-blue"
            >
              <Plus className="w-4 h-4" />
              创建工作区
            </button>
          </div>
        )}
      </div>

      {/* Create Workspace Modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-dark-surface rounded-2xl shadow-dark-xl border border-dark-border-subtle p-8 w-full max-w-md">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-accent-blue to-accent-purple flex items-center justify-center">
                <Folder className="w-5 h-5 text-white" />
              </div>
              <h2 className="text-lg font-semibold text-zinc-100">
                创建新工作区
              </h2>
            </div>
            <form onSubmit={createWorkspace} className="space-y-5">
              <div>
                <label className="block text-sm font-medium text-zinc-400 mb-2">
                  工作区名称
                </label>
                <input
                  type="text"
                  value={newWorkspace.name}
                  onChange={(e) => setNewWorkspace({ ...newWorkspace, name: e.target.value })}
                  placeholder="例如：图像去雾研究"
                  className="w-full px-4 py-3 bg-dark-elevated border border-dark-border-subtle rounded-xl text-zinc-200 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-accent-blue/50 focus:border-accent-blue/50 transition-all duration-200"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-zinc-400 mb-2">
                  描述（可选）
                </label>
                <textarea
                  value={newWorkspace.description}
                  onChange={(e) => setNewWorkspace({ ...newWorkspace, description: e.target.value })}
                  placeholder="描述这个研究项目的目标和方向"
                  className="w-full px-4 py-3 bg-dark-elevated border border-dark-border-subtle rounded-xl text-zinc-200 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-accent-blue/50 focus:border-accent-blue/50 h-24 resize-none transition-all duration-200"
                />
              </div>
              <div className="flex gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="flex-1 px-5 py-3 bg-dark-elevated hover:bg-dark-hover border border-dark-border-subtle rounded-xl text-sm font-medium text-zinc-400 hover:text-zinc-300 transition-all duration-200"
                >
                  取消
                </button>
                <button
                  type="submit"
                  className="flex-1 px-5 py-3 bg-gradient-to-r from-accent-blue to-accent-purple hover:opacity-90 text-white rounded-xl text-sm font-medium transition-all duration-200 shadow-glow-blue"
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
