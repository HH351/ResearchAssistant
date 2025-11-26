import { SearchResult } from '@/lib/api';
import { Plus, Check, ExternalLink } from 'lucide-react';

interface EnhancedSearchResultCardProps {
  paper: SearchResult['results'][0];
  onAddToWorkspace?: (paper: SearchResult['results'][0]) => void;
  isAdded?: boolean;
  isInWorkspace?: boolean;
}

export default function EnhancedSearchResultCard({ paper, onAddToWorkspace, isAdded = false, isInWorkspace = false }: EnhancedSearchResultCardProps) {
  const {
    title,
    authors,
    abstract,
    publication_year,
    venue,
    citation_count,
    pdf_url,
    first_author_hindex,
    influential_citations,
    open_access,
    source,
    relevance_score,
  } = paper;

  // Format author names - handle both string[] and {name: string}[] formats
  const authorNames = authors
    ?.slice(0, 3)
    .map((a: any) => typeof a === 'string' ? a : a.name)
    .join(', ');
  const hasMoreAuthors = authors && authors.length > 3;

  return (
    <div className="group bg-dark-surface rounded-xl border border-dark-border-subtle p-5 hover:bg-dark-elevated hover:border-dark-border-default transition-all duration-300">
      {/* Header with title and badges */}
      <div className="flex items-start justify-between gap-4 mb-3">
        <h3 className="text-sm font-medium text-zinc-200 leading-relaxed flex-1 group-hover:text-zinc-100 transition-colors">
          {title}
        </h3>
        <div className="flex items-center gap-2 shrink-0">
          {open_access && (
            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              开放获取
            </span>
          )}
          {source && (
            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-accent-blue/10 text-accent-blue border border-accent-blue/20">
              {source}
            </span>
          )}
        </div>
      </div>

      {/* Authors */}
      {authorNames && (
        <p className="text-xs text-zinc-500 mb-2">
          {authorNames}
          {hasMoreAuthors && <span className="text-zinc-600"> et al.</span>}
        </p>
      )}

      {/* Publication info */}
      <div className="flex items-center gap-2 text-xs text-zinc-500 mb-3">
        {publication_year && <span className="text-zinc-400">{publication_year}</span>}
        {venue && (
          <>
            <span className="text-zinc-700">·</span>
            <span className="italic truncate max-w-[200px]">{venue}</span>
          </>
        )}
      </div>

      {/* Abstract */}
      {abstract && (
        <p className="text-xs text-zinc-500 line-clamp-2 leading-relaxed mb-4">{abstract}</p>
      )}

      {/* Metrics row */}
      <div className="flex flex-wrap items-center gap-4 text-xs mb-4">
        {/* Citations */}
        {citation_count !== undefined && citation_count > 0 && (
          <div className="flex items-center gap-1.5">
            <span className="text-zinc-600">引用</span>
            <span className="font-medium text-zinc-300">{citation_count}</span>
          </div>
        )}

        {/* Influential citations */}
        {influential_citations !== undefined && influential_citations > 0 && (
          <div className="flex items-center gap-1.5">
            <span className="text-zinc-600">高影响</span>
            <span className="font-medium text-accent-purple">{influential_citations}</span>
          </div>
        )}

        {/* First author H-index */}
        {first_author_hindex !== undefined && first_author_hindex > 0 && (
          <div className="flex items-center gap-1.5">
            <span className="text-zinc-600">H-index</span>
            <span className="font-medium text-accent-blue">{first_author_hindex}</span>
          </div>
        )}

        {/* Relevance score */}
        {relevance_score !== undefined && relevance_score > 0 && (
          <div className="flex items-center gap-1.5">
            <span className="text-zinc-600">相关性</span>
            <span className="font-medium text-amber-400">{(relevance_score * 100).toFixed(0)}%</span>
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="flex items-center gap-3 pt-4 border-t border-dark-border-subtle">
        {pdf_url && (
          <a
            href={pdf_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-accent-blue hover:text-blue-400 hover:bg-accent-blue/10 rounded-lg transition-all duration-200"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            下载PDF
          </a>
        )}
        {isInWorkspace ? (
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-accent-blue bg-accent-blue/10 rounded-lg border border-accent-blue/20">
            <Check className="w-3.5 h-3.5" />
            已在工作空间
          </span>
        ) : onAddToWorkspace && (
          isAdded ? (
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-emerald-400 bg-emerald-500/10 rounded-lg border border-emerald-500/20">
              <Check className="w-3.5 h-3.5" />
              已添加
            </span>
          ) : (
            <button
              onClick={() => onAddToWorkspace(paper)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-zinc-400 hover:text-zinc-200 bg-dark-elevated hover:bg-dark-hover rounded-lg border border-dark-border-subtle hover:border-dark-border-default transition-all duration-200"
            >
              <Plus className="w-3.5 h-3.5" />
              添加到工作空间
            </button>
          )
        )}
      </div>
    </div>
  );
}
