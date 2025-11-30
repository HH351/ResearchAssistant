/**
 * QueuePositionIndicator - Displays task queue position and estimated wait time.
 *
 * Shows friendly messages based on queue status:
 * - When queued: "队列中，前方还有 X 个任务，预计等待 Y 秒"
 * - When running: "正在处理..."
 * - When first in line: "即将开始处理"
 */

import React from 'react';

export interface QueueStatus {
  task_id: string;
  status: 'queued' | 'running' | 'pending' | 'completed' | 'failed';
  queue_position?: number;
  estimated_wait_seconds?: number;
  message?: string;
  is_duplicate?: boolean;
}

interface QueuePositionIndicatorProps {
  status: QueueStatus;
  taskType?: 'mindmap' | 'idea' | 'search' | 'summary';
  className?: string;
  showEstimate?: boolean;
}

const taskTypeLabels: Record<string, string> = {
  mindmap: '思维导图生成',
  idea: '想法生成',
  search: '论文搜索',
  summary: '总结生成',
};

export const QueuePositionIndicator: React.FC<QueuePositionIndicatorProps> = ({
  status,
  taskType,
  className = '',
  showEstimate = true,
}) => {
  // Don't render if not queued or no position info
  if (status.status === 'completed' || status.status === 'failed') {
    return null;
  }

  const formatWaitTime = (seconds: number): string => {
    if (seconds < 60) {
      return `约 ${seconds} 秒`;
    }
    const minutes = Math.ceil(seconds / 60);
    return `约 ${minutes} 分钟`;
  };

  const getStatusMessage = (): string => {
    // If there's a custom message, use it
    if (status.message) {
      return status.message;
    }

    // Duplicate task
    if (status.is_duplicate) {
      return '已有相同任务在处理中';
    }

    // Running
    if (status.status === 'running') {
      const label = taskType ? taskTypeLabels[taskType] : '任务';
      return `${label}正在处理...`;
    }

    // Queued with position
    if (status.status === 'queued' || status.status === 'pending') {
      if (!status.queue_position || status.queue_position <= 1) {
        return '任务即将开始处理';
      }

      const ahead = status.queue_position - 1;
      let msg = `队列中，前方还有 ${ahead} 个任务`;

      if (showEstimate && status.estimated_wait_seconds) {
        msg += `，${formatWaitTime(status.estimated_wait_seconds)}`;
      }

      return msg;
    }

    return '任务已提交';
  };

  const getStatusColor = (): string => {
    switch (status.status) {
      case 'running':
        return 'text-blue-600';
      case 'queued':
      case 'pending':
        return status.queue_position && status.queue_position <= 1
          ? 'text-green-600'
          : 'text-amber-600';
      default:
        return 'text-gray-600';
    }
  };

  const getProgressWidth = (): string => {
    if (status.status === 'running') {
      return 'w-3/4';
    }
    if (status.queue_position) {
      // Progress based on position (higher position = less progress)
      const progress = Math.max(0, 100 - (status.queue_position - 1) * 10);
      return `w-[${progress}%]`;
    }
    return 'w-1/4';
  };

  return (
    <div className={`flex flex-col gap-2 p-3 rounded-lg bg-gray-50 border border-gray-200 ${className}`}>
      <div className="flex items-center gap-2">
        {/* Animated indicator */}
        {status.status === 'running' ? (
          <div className="w-4 h-4 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
        ) : (
          <div className="w-4 h-4 flex items-center justify-center">
            <div className="w-2 h-2 bg-amber-500 rounded-full animate-pulse" />
          </div>
        )}

        {/* Status message */}
        <span className={`text-sm font-medium ${getStatusColor()}`}>
          {getStatusMessage()}
        </span>
      </div>

      {/* Progress bar (only when queued) */}
      {(status.status === 'queued' || status.status === 'pending') && status.queue_position && (
        <div className="h-1.5 bg-gray-200 rounded-full overflow-hidden">
          <div
            className={`h-full bg-gradient-to-r from-amber-400 to-amber-500 rounded-full transition-all duration-500 ${getProgressWidth()}`}
          />
        </div>
      )}

      {/* Queue position badge */}
      {status.queue_position && status.queue_position > 1 && (
        <div className="flex items-center gap-1 text-xs text-gray-500">
          <svg
            className="w-3.5 h-3.5"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
          <span>
            排队位置：第 {status.queue_position} 位
          </span>
        </div>
      )}
    </div>
  );
};

export default QueuePositionIndicator;
