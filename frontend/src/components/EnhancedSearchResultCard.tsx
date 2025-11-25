import { SearchResult } from '@/lib/api';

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
    <div className="bg-white border border-gray-200 rounded-lg p-4 hover:shadow-md transition-shadow">
      {/* Header with title and badges */}
      <div className="flex items-start justify-between gap-3 mb-2">
        <h3 className="text-lg font-semibold text-gray-900 leading-tight flex-1">{title}</h3>
        <div className="flex flex-col gap-1">
          {open_access && (
            <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-green-100 text-green-800">
              🔓 开放获取
            </span>
          )}
          {source && (
            <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-800">
              {source}
            </span>
          )}
        </div>
      </div>

      {/* Authors */}
      {authorNames && (
        <p className="text-sm text-gray-600 mb-2">
          {authorNames}
          {hasMoreAuthors && <span className="text-gray-400"> et al.</span>}
        </p>
      )}

      {/* Publication info */}
      <div className="flex items-center gap-3 text-sm text-gray-500 mb-3">
        {publication_year && <span>{publication_year}</span>}
        {venue && (
          <>
            <span>•</span>
            <span className="italic">{venue}</span>
          </>
        )}
      </div>

      {/* Abstract */}
      {abstract && (
        <p className="text-sm text-gray-700 line-clamp-3 mb-3">{abstract}</p>
      )}

      {/* Metrics row */}
      <div className="flex items-center gap-4 text-sm mb-3">
        {/* Citations */}
        {citation_count !== undefined && citation_count > 0 && (
          <div className="flex items-center gap-1">
            <span className="text-gray-500">引用:</span>
            <span className="font-medium text-gray-900">{citation_count}</span>
          </div>
        )}

        {/* Influential citations */}
        {influential_citations !== undefined && influential_citations > 0 && (
          <div className="flex items-center gap-1">
            <span className="text-gray-500">高影响引用:</span>
            <span className="font-medium text-purple-600">{influential_citations}</span>
          </div>
        )}

        {/* First author H-index */}
        {first_author_hindex !== undefined && first_author_hindex > 0 && (
          <div className="flex items-center gap-1">
            <span className="text-gray-500">作者H-index:</span>
            <span className="font-medium text-blue-600">{first_author_hindex}</span>
          </div>
        )}

        {/* Relevance score */}
        {relevance_score !== undefined && relevance_score > 0 && (
          <div className="flex items-center gap-1">
            <span className="text-gray-500">相关性:</span>
            <span className="font-medium text-orange-600">{(relevance_score * 100).toFixed(0)}%</span>
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="flex items-center gap-2 pt-2 border-t border-gray-100">
        {pdf_url && (
          <a
            href={pdf_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-blue-600 hover:text-blue-700 hover:bg-blue-50 rounded transition-colors"
          >
            📄 下载PDF
          </a>
        )}
        {isInWorkspace ? (
          <span className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-blue-600 bg-blue-50 rounded">
            📁 已在工作空间
          </span>
        ) : onAddToWorkspace && (
          isAdded ? (
            <span className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-green-600 bg-green-50 rounded">
              ✓ 已添加
            </span>
          ) : (
            <button
              onClick={() => onAddToWorkspace(paper)}
              className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-gray-700 hover:text-gray-900 hover:bg-gray-100 rounded transition-colors"
            >
              ➕ 添加到工作空间
            </button>
          )
        )}
      </div>
    </div>
  );
}
