/**
 * 搜索查询构建器
 * 将结构化搜索条件组合成搜索文本
 */

import { SearchFilters } from '@/types';

/**
 * 将结构化搜索条件组合成搜索查询文本
 *
 * 组合规则:
 * 1. 关键词直接作为基础查询
 * 2. 期刊/会议: venue:"<value>"
 * 3. 返回数量: 返回X篇论文
 * 4. 时间范围: 直接追加用户输入 (如: 2020-2024, 近三年)
 * 5. 出版类型: type:<value>
 * 6. 引用数下限: citations:>n
 * 7. 排序方式: sort:<value>
 *
 * @param filters 结构化搜索条件
 * @returns 组合后的搜索查询文本
 */
export function buildSearchQuery(filters: SearchFilters): string {
  const parts: string[] = [];

  // 1. 关键词 (必填)
  const keywords = filters.keywords.trim();
  if (keywords) {
    parts.push(keywords);
  }

  // 2. 期刊/会议
  if (filters.venue?.trim()) {
    parts.push(`venue:"${filters.venue.trim()}"`);
  }

  // 3. 返回数量
  if (filters.resultLimit !== undefined && filters.resultLimit > 0) {
    parts.push(`返回${filters.resultLimit}篇论文`);
  }

  // 4. 时间范围 (直接追加用户输入的自然语言描述)
  if (filters.timeRange?.trim()) {
    parts.push(filters.timeRange.trim());
  }

  // 5. 出版类型
  if (filters.publicationType?.trim()) {
    parts.push(`type:${filters.publicationType.trim()}`);
  }

  // 6. 引用数下限
  if (filters.minCitations !== undefined && filters.minCitations > 0) {
    parts.push(`citations:>${filters.minCitations}`);
  }

  // 7. 排序方式
  if (filters.sortBy?.trim()) {
    parts.push(`sort:${filters.sortBy.trim()}`);
  }

  return parts.join(' ');
}

/**
 * 验证搜索条件是否有效
 * @param filters 搜索条件
 * @returns 是否有效
 */
export function isValidSearchFilters(filters: SearchFilters): boolean {
  return filters.keywords.trim().length > 0;
}

/**
 * 创建空的搜索条件对象
 * @returns 默认搜索条件
 */
export function createEmptySearchFilters(): SearchFilters {
  return {
    keywords: '',
    venue: '',
    resultLimit: undefined,
    timeRange: '',
    publicationType: '',
    minCitations: undefined,
    sortBy: '',
  };
}
