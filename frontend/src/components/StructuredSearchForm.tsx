/**
 * 结构化搜索表单组件
 * 提供7个搜索字段，自动组合成搜索查询文本
 */

import { useState } from 'react';
import { Search, ChevronDown, ChevronUp } from 'lucide-react';
import { SearchFilters } from '@/types';
import { buildSearchQuery, createEmptySearchFilters, isValidSearchFilters } from '@/lib/searchQuery';
import { PhotonBadge } from './PhotonBadge';

interface StructuredSearchFormProps {
  onSearch: (query: string) => void;
  searching: boolean;
  searchCost?: number;
}

export default function StructuredSearchForm({
  onSearch,
  searching,
  searchCost,
}: StructuredSearchFormProps) {
  const [filters, setFilters] = useState<SearchFilters>(createEmptySearchFilters());
  const [showAdvanced, setShowAdvanced] = useState(false);

  const isValid = isValidSearchFilters(filters);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!isValid || searching) return;

    const query = buildSearchQuery(filters);
    onSearch(query);
  };

  const updateFilter = <K extends keyof SearchFilters>(key: K, value: SearchFilters[K]) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
  };

  const handleMinCitationsChange = (value: string) => {
    const numValue = value === '' ? undefined : parseInt(value, 10);
    if (numValue === undefined || (!isNaN(numValue) && numValue >= 0)) {
      updateFilter('minCitations', numValue);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {/* 第一行: 关键词 + 搜索按钮 */}
      <div className="flex items-center space-x-4">
        <div className="flex-1 relative">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-neutral-500" />
          <input
            type="text"
            value={filters.keywords}
            onChange={(e) => updateFilter('keywords', e.target.value)}
            placeholder="输入搜索关键词（必填）"
            className="w-full pl-12 pr-4 py-4 border-2 border-neutral-200 rounded-lg focus:outline-none focus:border-primary-500 text-body"
          />
        </div>

        <button
          type="button"
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="flex items-center gap-2 px-4 py-4 border-2 border-neutral-200 rounded-lg hover:border-primary-400 hover:text-primary-600 transition-colors text-body"
        >
          <span>高级</span>
          {showAdvanced ? (
            <ChevronUp className="w-4 h-4" />
          ) : (
            <ChevronDown className="w-4 h-4" />
          )}
        </button>

        <button
          type="submit"
          disabled={!isValid || searching}
          className="px-6 py-4 bg-primary-500 text-white rounded-lg text-body font-medium hover:bg-primary-600 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 whitespace-nowrap"
        >
          {searching ? '搜索中...' : '搜索'}
          {searchCost && <PhotonBadge cost={searchCost} />}
        </button>
      </div>

      {/* 关键词为空提示 */}
      {filters.keywords.trim() === '' && (
        <p className="text-sm text-neutral-500">请输入关键词后搜索</p>
      )}

      {/* 第二行: 高级搜索字段 */}
      {showAdvanced && (
        <div className="bg-neutral-50 rounded-lg p-4 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {/* 期刊/会议 */}
            <div className="space-y-1">
              <label className="text-sm font-medium text-neutral-700">期刊/会议</label>
              <input
                type="text"
                value={filters.venue || ''}
                onChange={(e) => updateFilter('venue', e.target.value)}
                placeholder="如: Nature, ACL"
                className="w-full px-3 py-2 border border-neutral-200 rounded-md focus:outline-none focus:border-primary-500 text-sm"
              />
            </div>

            {/* 作者 */}
            <div className="space-y-1">
              <label className="text-sm font-medium text-neutral-700">作者</label>
              <input
                type="text"
                value={filters.author || ''}
                onChange={(e) => updateFilter('author', e.target.value)}
                placeholder="作者姓名"
                className="w-full px-3 py-2 border border-neutral-200 rounded-md focus:outline-none focus:border-primary-500 text-sm"
              />
            </div>

            {/* 时间范围 */}
            <div className="space-y-1">
              <label className="text-sm font-medium text-neutral-700">时间范围</label>
              <input
                type="text"
                value={filters.timeRange || ''}
                onChange={(e) => updateFilter('timeRange', e.target.value)}
                placeholder="如: 2020-2024, 近三年, 最近6个月"
                className="w-full px-3 py-2 border border-neutral-200 rounded-md focus:outline-none focus:border-primary-500 text-sm"
              />
            </div>

            {/* 出版类型 */}
            <div className="space-y-1">
              <label className="text-sm font-medium text-neutral-700">出版类型</label>
              <input
                type="text"
                value={filters.publicationType || ''}
                onChange={(e) => updateFilter('publicationType', e.target.value)}
                placeholder="如: journal, conference"
                className="w-full px-3 py-2 border border-neutral-200 rounded-md focus:outline-none focus:border-primary-500 text-sm"
              />
            </div>

            {/* 引用数下限 */}
            <div className="space-y-1">
              <label className="text-sm font-medium text-neutral-700">最低引用数</label>
              <input
                type="number"
                value={filters.minCitations ?? ''}
                onChange={(e) => handleMinCitationsChange(e.target.value)}
                placeholder="如: 100"
                min={0}
                className="w-full px-3 py-2 border border-neutral-200 rounded-md focus:outline-none focus:border-primary-500 text-sm"
              />
            </div>

            {/* 排序方式 */}
            <div className="space-y-1">
              <label className="text-sm font-medium text-neutral-700">排序方式</label>
              <input
                type="text"
                value={filters.sortBy || ''}
                onChange={(e) => updateFilter('sortBy', e.target.value)}
                placeholder="如: relevance, citations, date"
                className="w-full px-3 py-2 border border-neutral-200 rounded-md focus:outline-none focus:border-primary-500 text-sm"
              />
            </div>
          </div>

          {/* 查询预览 */}
          {isValid && (
            <div className="pt-2 border-t border-neutral-200">
              <p className="text-xs text-neutral-500">
                查询预览: <code className="bg-white px-2 py-1 rounded text-neutral-700">{buildSearchQuery(filters)}</code>
              </p>
            </div>
          )}
        </div>
      )}
    </form>
  );
}
