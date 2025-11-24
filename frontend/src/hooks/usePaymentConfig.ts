import { useState, useEffect } from 'react';
import { API_BASE_URL } from '@/lib/api';

export interface PaymentConfig {
  enabled: boolean;
  costs: {
    search: number;
    mindmap: number;
    chat: number;
    idea_generate: number;
    idea_feedback: number;
    summary: number;
  };
}

const defaultConfig: PaymentConfig = {
  enabled: false,
  costs: {
    search: 1,
    mindmap: 5,
    chat: 5,
    idea_generate: 5,
    idea_feedback: 1,
    summary: 5
  }
};

// 全局缓存，避免重复请求
let cachedConfig: PaymentConfig | null = null;
let fetchPromise: Promise<PaymentConfig> | null = null;

async function fetchPaymentConfig(): Promise<PaymentConfig> {
  if (cachedConfig) {
    return cachedConfig;
  }

  if (fetchPromise) {
    return fetchPromise;
  }

  fetchPromise = fetch(`${API_BASE_URL}/config/payment`, {
    credentials: 'include'
  })
    .then(res => {
      if (!res.ok) throw new Error('Failed to fetch payment config');
      return res.json();
    })
    .then(data => {
      cachedConfig = data;
      return data;
    })
    .catch(err => {
      console.warn('Failed to fetch payment config, using defaults:', err);
      return defaultConfig;
    })
    .finally(() => {
      fetchPromise = null;
    });

  return fetchPromise;
}

/**
 * 获取付费功能配置的 Hook
 *
 * 返回付费功能是否启用，以及各功能的光子费用配置。
 * 使用全局缓存，多个组件调用时只发送一次请求。
 */
export function usePaymentConfig() {
  const [config, setConfig] = useState<PaymentConfig>(cachedConfig || defaultConfig);
  const [loading, setLoading] = useState(!cachedConfig);

  useEffect(() => {
    if (cachedConfig) {
      setConfig(cachedConfig);
      setLoading(false);
      return;
    }

    fetchPaymentConfig().then(data => {
      setConfig(data);
      setLoading(false);
    });
  }, []);

  return {
    ...config,
    loading,
    // 便捷方法：获取指定功能的费用，付费未启用时返回 null
    getCost: (feature: keyof PaymentConfig['costs']): number | null => {
      return config.enabled ? config.costs[feature] : null;
    }
  };
}
