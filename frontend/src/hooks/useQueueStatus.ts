/**
 * useQueueStatus - Hook for polling task status with queue-aware handling.
 *
 * Features:
 * - Exponential backoff polling
 * - Automatic pause/resume
 * - Queue position tracking
 * - Status transition detection
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import type { QueueStatus } from '@/components/QueuePositionIndicator';

interface UseQueueStatusOptions {
  /** Initial polling interval in ms (default: 2000) */
  initialInterval?: number;
  /** Maximum polling interval in ms (default: 30000) */
  maxInterval?: number;
  /** Backoff multiplier (default: 1.5) */
  backoffMultiplier?: number;
  /** Auto-start polling (default: true) */
  autoStart?: boolean;
  /** Callback when status changes */
  onStatusChange?: (status: QueueStatus) => void;
  /** Callback when task completes */
  onComplete?: (status: QueueStatus) => void;
  /** Callback when task fails */
  onError?: (error: Error, status?: QueueStatus) => void;
}

interface UseQueueStatusResult {
  status: QueueStatus | null;
  isPolling: boolean;
  error: Error | null;
  startPolling: () => void;
  stopPolling: () => void;
  refresh: () => Promise<void>;
}

type StatusFetcher = (taskId: string) => Promise<QueueStatus>;

export function useQueueStatus(
  taskId: string | null,
  fetchStatus: StatusFetcher,
  options: UseQueueStatusOptions = {}
): UseQueueStatusResult {
  const {
    initialInterval = 2000,
    maxInterval = 30000,
    backoffMultiplier = 1.5,
    autoStart = true,
    onStatusChange,
    onComplete,
    onError,
  } = options;

  const [status, setStatus] = useState<QueueStatus | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const intervalRef = useRef<number>(initialInterval);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastStatusRef = useRef<string | null>(null);

  const clearPollingTimeout = useCallback(() => {
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }
  }, []);

  const fetchAndUpdate = useCallback(async () => {
    if (!taskId) return;

    try {
      const newStatus = await fetchStatus(taskId);
      setStatus(newStatus);
      setError(null);

      // Detect status change
      if (lastStatusRef.current !== newStatus.status) {
        lastStatusRef.current = newStatus.status;
        onStatusChange?.(newStatus);
      }

      // Handle completion
      if (newStatus.status === 'completed') {
        onComplete?.(newStatus);
        setIsPolling(false);
        return;
      }

      // Handle failure
      if (newStatus.status === 'failed') {
        const err = new Error(newStatus.message || 'Task failed');
        onError?.(err, newStatus);
        setIsPolling(false);
        return;
      }

      // Adjust interval based on queue position
      // If we're queued with high position, poll less frequently
      if (newStatus.queue_position && newStatus.queue_position > 3) {
        intervalRef.current = Math.min(
          intervalRef.current * backoffMultiplier,
          maxInterval
        );
      } else if (newStatus.status === 'running') {
        // When running, poll more frequently
        intervalRef.current = Math.max(initialInterval, intervalRef.current / backoffMultiplier);
      }
    } catch (err) {
      const error = err instanceof Error ? err : new Error(String(err));
      setError(error);
      onError?.(error);

      // Increase interval on error
      intervalRef.current = Math.min(
        intervalRef.current * backoffMultiplier,
        maxInterval
      );
    }
  }, [taskId, fetchStatus, backoffMultiplier, maxInterval, initialInterval, onStatusChange, onComplete, onError]);

  const scheduleNextPoll = useCallback(() => {
    if (!isPolling || !taskId) return;

    timeoutRef.current = setTimeout(async () => {
      await fetchAndUpdate();
      scheduleNextPoll();
    }, intervalRef.current);
  }, [isPolling, taskId, fetchAndUpdate]);

  const startPolling = useCallback(() => {
    if (!taskId) return;

    setIsPolling(true);
    intervalRef.current = initialInterval;
    lastStatusRef.current = null;

    // Immediate first fetch
    fetchAndUpdate().then(() => {
      scheduleNextPoll();
    });
  }, [taskId, initialInterval, fetchAndUpdate, scheduleNextPoll]);

  const stopPolling = useCallback(() => {
    setIsPolling(false);
    clearPollingTimeout();
  }, [clearPollingTimeout]);

  const refresh = useCallback(async () => {
    await fetchAndUpdate();
  }, [fetchAndUpdate]);

  // Auto-start polling when taskId changes
  useEffect(() => {
    if (taskId && autoStart) {
      startPolling();
    }

    return () => {
      clearPollingTimeout();
    };
  }, [taskId, autoStart, startPolling, clearPollingTimeout]);

  // Schedule next poll when isPolling changes
  useEffect(() => {
    if (isPolling && taskId && status) {
      scheduleNextPoll();
    }
  }, [isPolling, taskId, status, scheduleNextPoll]);

  return {
    status,
    isPolling,
    error,
    startPolling,
    stopPolling,
    refresh,
  };
}

export default useQueueStatus;
