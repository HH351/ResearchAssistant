/**
 * 结构化搜索表单组件 - Premium Dark Theme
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
      <div className="flex items-center gap-3" data-tour="search-input">
        <div className="flex-1 relative">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-zinc-600" />
          <input
            type="text"
            value={filters.keywords}
            onChange={(e) => updateFilter('keywords', e.target.value)}
            placeholder="输入搜索关键词"
            className="w-full pl-12 pr-4 py-3 bg-dark-elevated border border-dark-border-subtle rounded-xl focus:outline-none focus:border-accent-blue focus:ring-1 focus:ring-accent-blue/20 text-sm text-zinc-100 placeholder:text-zinc-600 transition-all duration-200"
          />
        </div>

        <button
          type="button"
          onClick={() => setShowAdvanced(!showAdvanced)}
          data-tour="advanced-search-btn"
          className="flex items-center gap-2 px-4 py-3 bg-dark-elevated border border-dark-border-subtle rounded-xl hover:bg-dark-hover hover:border-dark-border-default transition-all duration-200 text-sm text-zinc-400 hover:text-zinc-300"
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
          className="px-5 py-3 bg-accent-blue text-white rounded-xl text-sm font-medium hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 whitespace-nowrap transition-all duration-200 shadow-glow-blue/50"
        >
          {searching ? '搜索中...' : '搜索'}
          {searchCost && <PhotonBadge cost={searchCost} />}
        </button>
      </div>

      {/* 关键词为空提示 */}
      {filters.keywords.trim() === '' && (
        <p className="text-xs text-zinc-600">请输入关键词后搜索</p>
      )}

      {/* 第二行: 高级搜索字段 */}
      {showAdvanced && (
        <div className="bg-dark-elevated rounded-xl p-5 space-y-4 border border-dark-border-subtle">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {/* 期刊/会议 */}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-zinc-500">期刊/会议</label>
              <input
                type="text"
                value={filters.venue || ''}
                onChange={(e) => updateFilter('venue', e.target.value)}
                placeholder="如: Nature, ACL"
                className="w-full px-3 py-2.5 bg-dark-base border border-dark-border-subtle rounded-lg focus:outline-none focus:border-accent-blue text-sm text-zinc-200 placeholder:text-zinc-600 transition-all duration-200"
              />
            </div>

            {/* 返回数量 */}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-zinc-500">返回数量</label>
              <input
                type="number"
                value={filters.resultLimit ?? ''}
                onChange={(e) => {
                  const value = e.target.value === '' ? undefined : parseInt(e.target.value, 10);
                  if (value === undefined || (!isNaN(value) && value > 0)) {
                    updateFilter('resultLimit', value);
                  }
                }}
                placeholder="如: 10, 20"
                min={1}
                className="w-full px-3 py-2.5 bg-dark-base border border-dark-border-subtle rounded-lg focus:outline-none focus:border-accent-blue text-sm text-zinc-200 placeholder:text-zinc-600 transition-all duration-200"
              />
            </div>

            {/* 时间范围 */}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-zinc-500">时间范围</label>
              <input
                type="text"
                value={filters.timeRange || ''}
                onChange={(e) => updateFilter('timeRange', e.target.value)}
                placeholder="如: 2020-2024, 近三年"
                className="w-full px-3 py-2.5 bg-dark-base border border-dark-border-subtle rounded-lg focus:outline-none focus:border-accent-blue text-sm text-zinc-200 placeholder:text-zinc-600 transition-all duration-200"
              />
            </div>

            {/* 出版类型 */}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-zinc-500">出版类型</label>
              <input
                type="text"
                value={filters.publicationType || ''}
                onChange={(e) => updateFilter('publicationType', e.target.value)}
                placeholder="如: journal, conference"
                className="w-full px-3 py-2.5 bg-dark-base border border-dark-border-subtle rounded-lg focus:outline-none focus:border-accent-blue text-sm text-zinc-200 placeholder:text-zinc-600 transition-all duration-200"
              />
            </div>

            {/* 引用数下限 */}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-zinc-500">最低引用数</label>
              <input
                type="number"
                value={filters.minCitations ?? ''}
                onChange={(e) => handleMinCitationsChange(e.target.value)}
                placeholder="如: 100"
                min={0}
                className="w-full px-3 py-2.5 bg-dark-base border border-dark-border-subtle rounded-lg focus:outline-none focus:border-accent-blue text-sm text-zinc-200 placeholder:text-zinc-600 transition-all duration-200"
              />
            </div>

            {/* 排序方式 */}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-zinc-500">排序方式</label>
              <input
                type="text"
                value={filters.sortBy || ''}
                onChange={(e) => updateFilter('sortBy', e.target.value)}
                placeholder="如: relevance, citations"
                className="w-full px-3 py-2.5 bg-dark-base border border-dark-border-subtle rounded-lg focus:outline-none focus:border-accent-blue text-sm text-zinc-200 placeholder:text-zinc-600 transition-all duration-200"
              />
            </div>
          </div>

          {/* 查询预览 */}
          {isValid && (
            <div className="pt-4 border-t border-dark-border-subtle">
              <p className="text-xs text-zinc-500">
                查询预览: <code className="bg-dark-base px-2 py-1 rounded-md text-zinc-300 text-xs font-mono">{buildSearchQuery(filters)}</code>
              </p>
            </div>
          )}
        </div>
      )}
    </form>
  );
}
