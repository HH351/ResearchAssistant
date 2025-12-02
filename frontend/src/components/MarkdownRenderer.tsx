import { memo, useState, useCallback, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { ImageOff } from 'lucide-react';

interface MarkdownRendererProps {
  content: string;
  className?: string;
}

interface ImageWithLoadingProps {
  src?: string;
  alt?: string;
}

/**
 * 独立的图片加载组件，避免在 ReactMarkdown 渲染时重新创建
 * 处理了缓存图片不触发 onLoad 的问题
 */
const ImageWithLoading = memo(function ImageWithLoading({ src, alt }: ImageWithLoadingProps) {
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);
  const imgRef = useRef<HTMLImageElement>(null);

  // 当 src 变化时重置状态
  useEffect(() => {
    setIsLoading(true);
    setHasError(false);
  }, [src]);

  // 处理缓存图片：如果图片已经加载完成，直接设置状态
  useEffect(() => {
    const img = imgRef.current;
    if (img && img.complete && img.naturalWidth > 0) {
      setIsLoading(false);
    }
  }, [src]);

  const handleLoad = useCallback(() => {
    setIsLoading(false);
  }, []);

  const handleError = useCallback(() => {
    setIsLoading(false);
    setHasError(true);
  }, []);

  if (hasError) {
    return (
      <figure className="my-4 flex flex-col items-center">
        <div className="w-full max-w-md h-48 bg-zinc-800 rounded-lg flex flex-col items-center justify-center text-zinc-500 border border-zinc-700">
          <ImageOff className="w-8 h-8 mb-2" />
          <span className="text-xs">图片加载失败</span>
        </div>
        {alt && (
          <figcaption className="mt-2 text-xs text-zinc-400 text-center max-w-md">
            {alt}
          </figcaption>
        )}
      </figure>
    );
  }

  return (
    <figure className="my-4 flex flex-col items-center relative">
      {isLoading && (
        <div className="w-full max-w-md h-48 bg-zinc-800 rounded-lg animate-pulse flex items-center justify-center">
          <span className="text-xs text-zinc-500">加载中...</span>
        </div>
      )}
      <img
        ref={imgRef}
        src={src}
        alt={alt || ''}
        loading="lazy"
        onLoad={handleLoad}
        onError={handleError}
        className={`max-w-full h-auto rounded-lg border border-zinc-700 shadow-md ${
          isLoading ? 'invisible absolute top-0 left-0' : 'visible'
        }`}
        style={{ maxHeight: '400px' }}
      />
      {alt && !isLoading && (
        <figcaption className="mt-2 text-xs text-zinc-400 text-center max-w-md">
          {alt}
        </figcaption>
      )}
    </figure>
  );
});

/**
 * Markdown 渲染组件
 * 用于渲染 AI 助手的回复内容，支持 GFM (GitHub Flavored Markdown)
 */
export const MarkdownRenderer = memo(function MarkdownRenderer({
  content,
  className = '',
}: MarkdownRendererProps) {
  return (
    <div className={`markdown-content ${className}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
        // 标题
        h1: ({ children }) => (
          <h1 className="text-base font-bold mt-3 mb-2 first:mt-0">{children}</h1>
        ),
        h2: ({ children }) => (
          <h2 className="text-sm font-bold mt-3 mb-2 first:mt-0">{children}</h2>
        ),
        h3: ({ children }) => (
          <h3 className="text-xs font-bold mt-2 mb-1 first:mt-0">{children}</h3>
        ),
        h4: ({ children }) => (
          <h4 className="text-xs font-semibold mt-2 mb-1 first:mt-0">{children}</h4>
        ),
        h5: ({ children }) => (
          <h5 className="text-xs font-semibold mt-1 mb-1 first:mt-0">{children}</h5>
        ),
        h6: ({ children }) => (
          <h6 className="text-xs font-medium mt-1 mb-1 first:mt-0">{children}</h6>
        ),
        // 段落
        p: ({ children }) => (
          <p className="text-xs leading-relaxed mb-2 last:mb-0">{children}</p>
        ),
        // 列表
        ul: ({ children }) => (
          <ul className="list-disc list-inside text-xs mb-2 space-y-1 pl-2">{children}</ul>
        ),
        ol: ({ children }) => (
          <ol className="list-decimal list-inside text-xs mb-2 space-y-1 pl-2">{children}</ol>
        ),
        li: ({ children }) => (
          <li className="leading-relaxed">{children}</li>
        ),
        // 代码块
        pre: ({ children }) => (
          <pre className="bg-zinc-900 rounded-lg p-3 my-2 overflow-x-auto text-xs border border-zinc-700">
            {children}
          </pre>
        ),
        code: ({ className, children, ...props }) => {
          const isInline = !className;
          if (isInline) {
            return (
              <code className="bg-zinc-800 text-amber-400 px-1.5 py-0.5 rounded text-xs font-mono" {...props}>
                {children}
              </code>
            );
          }
          return (
            <code className="text-zinc-200 font-mono text-xs" {...props}>
              {children}
            </code>
          );
        },
        // 链接
        a: ({ href, children }) => (
          <a
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            className="text-accent-blue hover:underline"
          >
            {children}
          </a>
        ),
        // 粗体/斜体
        strong: ({ children }) => (
          <strong className="font-semibold text-zinc-100">{children}</strong>
        ),
        em: ({ children }) => (
          <em className="italic text-zinc-300">{children}</em>
        ),
        // 引用块
        blockquote: ({ children }) => (
          <blockquote className="border-l-2 border-zinc-600 pl-3 my-2 text-zinc-400 italic">
            {children}
          </blockquote>
        ),
        // 水平线
        hr: () => <hr className="border-zinc-700 my-3" />,
        // 图片 - 支持图文总结的论文Figure
        // 使用独立的 ImageWithLoading 组件避免状态问题
        img: ({ src, alt }) => <ImageWithLoading src={src} alt={alt} />,
        // 表格
        table: ({ children }) => (
          <div className="overflow-x-auto my-2">
            <table className="min-w-full text-xs border-collapse">{children}</table>
          </div>
        ),
        thead: ({ children }) => (
          <thead className="bg-zinc-800">{children}</thead>
        ),
        tbody: ({ children }) => (
          <tbody className="divide-y divide-zinc-700">{children}</tbody>
        ),
        tr: ({ children }) => (
          <tr className="border-b border-zinc-700">{children}</tr>
        ),
        th: ({ children }) => (
          <th className="px-2 py-1.5 text-left font-semibold text-zinc-300">{children}</th>
        ),
        td: ({ children }) => (
          <td className="px-2 py-1.5 text-zinc-400">{children}</td>
        ),
      }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
});

export default MarkdownRenderer;
