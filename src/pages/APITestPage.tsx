/**
 * API测试页面
 * 用于测试FastAPI后端连接
 */

import { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { workspaceAPI, paperAPI } from '../lib/api';

export default function APITestPage() {
  const { user } = useAuth();
  const [testResults, setTestResults] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);

  const addResult = (message: string) => {
    setTestResults(prev => [...prev, `[${new Date().toLocaleTimeString()}] ${message}`]);
  };

  const testHealthCheck = async () => {
    try {
      addResult('测试健康检查...');
      const response = await fetch('http://localhost:8000/health');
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
    <div className="min-h-screen bg-neutral-50 p-8">
      <div className="max-w-4xl mx-auto">
        <div className="bg-white rounded-xl shadow-lg p-8">
          <h1 className="text-3xl font-bold text-neutral-900 mb-2">
            API连接测试
          </h1>
          <p className="text-neutral-600 mb-6">
            测试FastAPI后端连接和基本功能
          </p>

          {user && (
            <div className="bg-primary-50 border-l-4 border-primary-500 p-4 mb-6">
              <p className="text-sm text-primary-900">
                <strong>当前用户:</strong> {user.email}
              </p>
            </div>
          )}

          <div className="space-y-4 mb-6">
            <button
              onClick={runAllTests}
              disabled={loading}
              className="w-full bg-primary-500 text-white py-3 px-6 rounded-lg font-medium hover:bg-primary-600 transition-colors disabled:opacity-50"
            >
              {loading ? '测试中...' : '运行所有测试'}
            </button>

            <div className="grid grid-cols-2 gap-4">
              <button
                onClick={testHealthCheck}
                disabled={loading}
                className="bg-neutral-100 text-neutral-900 py-2 px-4 rounded-lg hover:bg-neutral-200 transition-colors disabled:opacity-50"
              >
                健康检查
              </button>

              <button
                onClick={testWorkspaceList}
                disabled={loading}
                className="bg-neutral-100 text-neutral-900 py-2 px-4 rounded-lg hover:bg-neutral-200 transition-colors disabled:opacity-50"
              >
                获取工作空间
              </button>

              <button
                onClick={testCreateWorkspace}
                disabled={loading}
                className="bg-neutral-100 text-neutral-900 py-2 px-4 rounded-lg hover:bg-neutral-200 transition-colors disabled:opacity-50"
              >
                创建工作空间
              </button>

              <button
                onClick={testSearchPapers}
                disabled={loading}
                className="bg-neutral-100 text-neutral-900 py-2 px-4 rounded-lg hover:bg-neutral-200 transition-colors disabled:opacity-50"
              >
                搜索论文
              </button>
            </div>
          </div>

          <div className="bg-neutral-900 text-neutral-100 rounded-lg p-4 font-mono text-sm max-h-96 overflow-y-auto">
            <div className="flex items-center justify-between mb-2">
              <span className="text-neutral-400">测试结果</span>
              <button
                onClick={() => setTestResults([])}
                className="text-neutral-400 hover:text-white text-xs"
              >
                清空
              </button>
            </div>
            {testResults.length === 0 ? (
              <p className="text-neutral-500">等待测试...</p>
            ) : (
              <div className="space-y-1">
                {testResults.map((result, index) => (
                  <div key={index} className="text-xs">
                    {result}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="mt-6 p-4 bg-neutral-50 rounded-lg">
            <h3 className="font-semibold text-neutral-900 mb-2">配置信息</h3>
            <div className="space-y-1 text-sm text-neutral-600">
              <p><strong>后端地址:</strong> {import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}</p>
              <p><strong>Token:</strong> {localStorage.getItem('access_token') ? '已设置' : '未设置'}</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
