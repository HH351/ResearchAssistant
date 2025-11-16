import { useEffect, useState } from 'react';
import { TaskStatus } from '@/lib/api';

interface SearchProgressIndicatorProps {
  status?: TaskStatus;
  className?: string;
}

const stageLabels: Record<string, string> = {
  created: '任务已创建',
  parsing: '正在解析查询',
  searching: '正在搜索数据源',
  ranking: '正在排序结果',
  completed: '搜索完成',
  failed: '搜索失败',
};

export default function SearchProgressIndicator({ status, className = '' }: SearchProgressIndicatorProps) {
  const [dots, setDots] = useState('');

  // Animated dots for loading
  useEffect(() => {
    if (status && status.status !== 'completed' && status.status !== 'failed') {
      const interval = setInterval(() => {
        setDots(prev => (prev.length >= 3 ? '' : prev + '.'));
      }, 500);
      return () => clearInterval(interval);
    }
  }, [status]);

  if (!status) {
    return null;
  }

  const { status: taskStatus, progress } = status;
  const percent = progress?.overall_percent || 0;
  const stage = stageLabels[taskStatus] || taskStatus;

  return (
    <div className={`bg-white border border-gray-200 rounded-lg p-4 ${className}`}>
      {/* Status header */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          {taskStatus === 'failed' ? (
            <span className="text-red-500">❌</span>
          ) : taskStatus === 'completed' ? (
            <span className="text-green-500">✅</span>
          ) : (
            <div className="animate-spin rounded-full h-4 w-4 border-2 border-blue-500 border-t-transparent" />
          )}
          <span className="font-medium text-gray-900">
            {stage}{taskStatus !== 'completed' && taskStatus !== 'failed' && dots}
          </span>
        </div>
        <span className="text-sm text-gray-500">{percent}%</span>
      </div>

      {/* Progress bar */}
      <div className="w-full bg-gray-200 rounded-full h-2 mb-3">
        <div
          className={`h-2 rounded-full transition-all duration-300 ${
            taskStatus === 'failed'
              ? 'bg-red-500'
              : taskStatus === 'completed'
              ? 'bg-green-500'
              : 'bg-blue-500'
          }`}
          style={{ width: `${percent}%` }}
        />
      </div>

      {/* Stage description */}
      {progress?.stage_description && (
        <p className="text-sm text-gray-600 mb-3">{progress.stage_description}</p>
      )}

      {/* Per-source progress */}
      {progress?.sources && progress.sources.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-medium text-gray-700">数据源状态:</p>
          <div className="grid grid-cols-2 gap-2">
            {progress.sources.map((source, index) => (
              <div
                key={index}
                className="flex items-center justify-between text-xs bg-gray-50 rounded px-2 py-1"
              >
                <span className="font-medium text-gray-700">{source.source}</span>
                <div className="flex items-center gap-1">
                  {source.status === 'completed' ? (
                    <>
                      <span className="text-green-600">✓</span>
                      {source.result_count !== undefined && (
                        <span className="text-gray-500">({source.result_count})</span>
                      )}
                    </>
                  ) : source.status === 'failed' ? (
                    <span className="text-red-600" title={source.error}>
                      ✗
                    </span>
                  ) : (
                    <div className="animate-spin rounded-full h-3 w-3 border border-blue-400 border-t-transparent" />
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Error message */}
      {taskStatus === 'failed' && status.error && (
        <div className="mt-3 p-2 bg-red-50 border border-red-200 rounded text-sm text-red-700">
          错误: {status.error}
        </div>
      )}
    </div>
  );
}
