import { useEffect, useState } from 'react';
import { TaskStatus } from '@/lib/api';
import { Check, X, Loader2 } from 'lucide-react';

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
    <div className={`bg-dark-elevated rounded-xl border border-dark-border-subtle p-4 ${className}`}>
      {/* Status header */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2.5">
          {taskStatus === 'failed' ? (
            <div className="w-5 h-5 rounded-full bg-red-500/20 flex items-center justify-center">
              <X className="w-3 h-3 text-red-400" />
            </div>
          ) : taskStatus === 'completed' ? (
            <div className="w-5 h-5 rounded-full bg-emerald-500/20 flex items-center justify-center">
              <Check className="w-3 h-3 text-emerald-400" />
            </div>
          ) : (
            <Loader2 className="w-4 h-4 text-accent-blue animate-spin" />
          )}
          <span className="text-sm font-medium text-zinc-200">
            {stage}{taskStatus !== 'completed' && taskStatus !== 'failed' && dots}
          </span>
        </div>
        <span className="text-xs text-zinc-500 font-medium">{percent}%</span>
      </div>

      {/* Progress bar */}
      <div className="w-full bg-dark-base rounded-full h-1.5 mb-3 overflow-hidden">
        <div
          className={`h-1.5 rounded-full transition-all duration-500 ${
            taskStatus === 'failed'
              ? 'bg-red-500'
              : taskStatus === 'completed'
              ? 'bg-emerald-400'
              : 'bg-gradient-to-r from-accent-blue to-accent-purple'
          }`}
          style={{ width: `${percent}%` }}
        />
      </div>

      {/* Stage description */}
      {progress?.stage_description && (
        <p className="text-xs text-zinc-500 mb-3">{progress.stage_description}</p>
      )}

      {/* Per-source progress */}
      {progress?.sources && progress.sources.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-medium text-zinc-600">数据源状态</p>
          <div className="grid grid-cols-2 gap-2">
            {progress.sources.map((source, index) => (
              <div
                key={index}
                className="flex items-center justify-between text-xs bg-dark-base rounded-lg px-3 py-2 border border-dark-border-subtle"
              >
                <span className="font-medium text-zinc-300">{source.source}</span>
                <div className="flex items-center gap-1.5">
                  {source.status === 'completed' ? (
                    <>
                      <Check className="w-3 h-3 text-emerald-400" />
                      {source.result_count !== undefined && (
                        <span className="text-zinc-500">({source.result_count})</span>
                      )}
                    </>
                  ) : source.status === 'failed' ? (
                    <X className="w-3 h-3 text-red-400" title={source.error} />
                  ) : (
                    <Loader2 className="w-3 h-3 text-accent-blue animate-spin" />
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Error message */}
      {taskStatus === 'failed' && status.error && (
        <div className="mt-3 p-3 bg-red-500/10 border border-red-500/20 rounded-lg text-xs text-red-400">
          {status.error}
        </div>
      )}
    </div>
  );
}
