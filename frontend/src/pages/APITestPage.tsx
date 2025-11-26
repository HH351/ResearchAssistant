/**
 * API测试页面
 * 用于测试FastAPI后端连接
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { workspaceAPI, paperAPI } from '../lib/api';
import { ArrowLeft, Play, Trash2, Server, Database, Search, FolderPlus, User, Terminal } from 'lucide-react';

export default function APITestPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [testResults, setTestResults] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);

  const addResult = (message: string) => {
    setTestResults(prev => [...prev, `[${new Date().toLocaleTimeString()}] ${message}`]);
  };

  const testHealthCheck = async () => {
    try {
      addResult('测试健康检查...');
      const response = await fetch('/health');
      const data = await response.json();
      addResult(`✅ 健康检查成功: ${JSON.stringify(data)}`);
    } catch (error) {
      addResult(`❌ 健康检查失败: ${error}`);
    }
  };

  const testWorkspaceList = async () => {
    try {
      addResult('测试获取工作空间列表...');
      const workspaces = await workspaceAPI.list();
      addResult(`✅ 获取工作空间成功，共 ${workspaces.length} 个`);
    } catch (error: any) {
      addResult(`❌ 获取工作空间失败: ${error.message}`);
    }
  };

  const testCreateWorkspace = async () => {
    try {
      addResult('测试创建工作空间...');
      const workspace = await workspaceAPI.create({
        name: `测试工作空间 ${Date.now()}`,
        description: '这是一个API测试工作空间',
      });
      addResult(`✅ 创建工作空间成功: ${workspace.name}`);
    } catch (error: any) {
      addResult(`❌ 创建工作空间失败: ${error.message}`);
    }
  };

  const testSearchPapers = async () => {
    try {
      addResult('测试搜索论文...');
      const result = await paperAPI.search('machine learning', 5);
      addResult(`✅ 搜索论文成功，找到 ${result.data.papers.length} 篇`);
    } catch (error: any) {
      addResult(`❌ 搜索论文失败: ${error.message}`);
    }
  };

  const runAllTests = async () => {
    setLoading(true);
    setTestResults([]);

    await testHealthCheck();
    await new Promise(resolve => setTimeout(resolve, 500));

    await testWorkspaceList();
    await new Promise(resolve => setTimeout(resolve, 500));

    await testCreateWorkspace();
    await new Promise(resolve => setTimeout(resolve, 500));

    await testSearchPapers();

    setLoading(false);
    addResult('🎉 所有测试完成！');
  };

  return (
    <div className="min-h-screen bg-dark-base">
      {/* Navigation Bar */}
      <nav className="bg-dark-surface/80 backdrop-blur-xl border-b border-dark-border-subtle sticky top-0 z-50">
        <div className="max-w-4xl mx-auto px-6 h-14 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => navigate(-1)}
              className="p-2 -ml-2 text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover rounded-lg transition-all duration-200"
            >
              <ArrowLeft className="w-5 h-5" />
            </button>
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-cyan-500 flex items-center justify-center">
              <Terminal className="w-4 h-4 text-white" />
            </div>
            <span className="text-sm font-semibold text-zinc-100">API 测试</span>
          </div>
          {user && (
            <div className="flex items-center gap-2 px-3 py-1.5 bg-dark-elevated rounded-lg border border-dark-border-subtle">
              <User className="w-3.5 h-3.5 text-zinc-500" />
              <span className="text-xs text-zinc-400 font-mono">{user.user_id || user.email}</span>
            </div>
          )}
        </div>
      </nav>

      <div className="max-w-4xl mx-auto px-6 py-12">
        {/* Header */}
        <div className="mb-10">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
            <span className="text-xs text-zinc-500 uppercase tracking-wider">Developer Tools</span>
          </div>
          <h1 className="text-3xl font-bold text-zinc-100 mb-3 tracking-tight">
            API 连接测试
          </h1>
          <p className="text-base text-zinc-500 leading-relaxed">
            测试 FastAPI 后端连接和基本功能
          </p>
        </div>

        {/* User Info Card */}
        {user && (
          <div className="bg-dark-surface rounded-xl border border-dark-border-subtle p-4 mb-8">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-accent-blue/20 to-accent-purple/20 flex items-center justify-center">
                <User className="w-5 h-5 text-accent-blue" />
              </div>
              <div>
                <p className="text-xs text-zinc-500 mb-0.5">当前用户</p>
                <p className="text-sm font-medium text-zinc-200 font-mono">
                  {user.user_id || user.email}
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Test Actions */}
        <div className="bg-dark-surface rounded-xl border border-dark-border-subtle p-6 mb-6">
          <div className="space-y-4">
            {/* Run All Tests Button */}
            <button
              onClick={runAllTests}
              disabled={loading}
              className="w-full flex items-center justify-center gap-2 bg-gradient-to-r from-accent-blue to-accent-purple hover:opacity-90 text-white py-3.5 px-6 rounded-xl font-medium transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed shadow-glow-blue"
            >
              <Play className="w-4 h-4" />
              {loading ? '测试中...' : '运行所有测试'}
            </button>

            {/* Individual Test Buttons */}
            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={testHealthCheck}
                disabled={loading}
                className="flex items-center justify-center gap-2 bg-dark-elevated hover:bg-dark-hover border border-dark-border-subtle text-zinc-300 py-2.5 px-4 rounded-xl text-sm font-medium transition-all duration-200 disabled:opacity-50"
              >
                <Server className="w-4 h-4 text-emerald-500" />
                健康检查
              </button>

              <button
                onClick={testWorkspaceList}
                disabled={loading}
                className="flex items-center justify-center gap-2 bg-dark-elevated hover:bg-dark-hover border border-dark-border-subtle text-zinc-300 py-2.5 px-4 rounded-xl text-sm font-medium transition-all duration-200 disabled:opacity-50"
              >
                <Database className="w-4 h-4 text-accent-blue" />
                获取工作空间
              </button>

              <button
                onClick={testCreateWorkspace}
                disabled={loading}
                className="flex items-center justify-center gap-2 bg-dark-elevated hover:bg-dark-hover border border-dark-border-subtle text-zinc-300 py-2.5 px-4 rounded-xl text-sm font-medium transition-all duration-200 disabled:opacity-50"
              >
                <FolderPlus className="w-4 h-4 text-accent-purple" />
                创建工作空间
              </button>

              <button
                onClick={testSearchPapers}
                disabled={loading}
                className="flex items-center justify-center gap-2 bg-dark-elevated hover:bg-dark-hover border border-dark-border-subtle text-zinc-300 py-2.5 px-4 rounded-xl text-sm font-medium transition-all duration-200 disabled:opacity-50"
              >
                <Search className="w-4 h-4 text-amber-500" />
                搜索论文
              </button>
            </div>
          </div>
        </div>

        {/* Results Terminal */}
        <div className="bg-dark-elevated rounded-xl border border-dark-border-subtle overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 bg-dark-surface border-b border-dark-border-subtle">
            <div className="flex items-center gap-2">
              <Terminal className="w-4 h-4 text-zinc-500" />
              <span className="text-xs font-medium text-zinc-400">测试结果</span>
            </div>
            <button
              onClick={() => setTestResults([])}
              className="flex items-center gap-1.5 px-2.5 py-1 text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover rounded-lg text-xs transition-colors"
            >
              <Trash2 className="w-3 h-3" />
              清空
            </button>
          </div>
          <div className="p-4 font-mono text-sm max-h-96 overflow-y-auto">
            {testResults.length === 0 ? (
              <p className="text-zinc-600">等待测试...</p>
            ) : (
              <div className="space-y-1.5">
                {testResults.map((result, index) => (
                  <div
                    key={index}
                    className={`text-xs leading-relaxed ${
                      result.includes('✅') ? 'text-emerald-400' :
                      result.includes('❌') ? 'text-red-400' :
                      result.includes('🎉') ? 'text-amber-400' :
                      'text-zinc-400'
                    }`}
                  >
                    {result}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Config Info */}
        <div className="mt-6 bg-dark-surface rounded-xl border border-dark-border-subtle p-5">
          <h3 className="text-sm font-semibold text-zinc-300 mb-4 flex items-center gap-2">
            <Server className="w-4 h-4 text-zinc-500" />
            配置信息
          </h3>
          <div className="space-y-3">
            <div className="flex items-center justify-between py-2 border-b border-dark-border-subtle">
              <span className="text-xs text-zinc-500">后端地址</span>
              <span className="text-xs text-zinc-300 font-mono">
                {import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}
              </span>
            </div>
            <div className="flex items-center justify-between py-2">
              <span className="text-xs text-zinc-500">Token</span>
              <span className={`text-xs font-medium px-2 py-0.5 rounded-lg ${
                localStorage.getItem('access_token')
                  ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                  : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
              }`}>
                {localStorage.getItem('access_token') ? '已设置' : '未设置'}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
