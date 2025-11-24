import { NodeProps, Handle } from 'reactflow';
import { useCallback, useMemo, useState } from 'react';
import { ChevronRight, ChevronDown } from 'lucide-react';

const TITLE_LIMIT = 48;
const SUMMARY_LIMIT = 110;

const truncate = (value: string, limit: number) => {
  if (!value) return '';
  return value.length > limit ? `${value.slice(0, limit).trim()}…` : value;
};

// Custom node component for mindmap nodes
// Enforces compact sizing and shows full text on hover
export const CustomNode = ({ data, selected }: NodeProps) => {
  const [isSummaryHovered, setIsSummaryHovered] = useState(false);

  const handleCollapse = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    data.onCollapse?.(data.id);
  }, [data]);

  const handleClick = useCallback((e: React.MouseEvent) => {
    // Prevent event from bubbling to ReactFlow's node click handler
    e.stopPropagation();
    data.onClick?.();
  }, [data]);

  const truncatedTitle = useMemo(
    () => truncate(data.title || '', TITLE_LIMIT),
    [data.title]
  );
  const summaryText = data.summary || '';
  const truncatedSummary = useMemo(
    () => truncate(summaryText, SUMMARY_LIMIT),
    [summaryText]
  );
  const showSummaryTooltip = summaryText.length > SUMMARY_LIMIT;

  const level = data.level || 1;
  const palette = (() => {
    if (level === 1) {
      return {
        background: 'linear-gradient(135deg, #252347, #141327)',
        border: 'rgba(147, 197, 253, 0.5)',
        glow: '0 26px 40px rgba(99, 102, 241, 0.35)',
        accent: '#c7d2fe',
        text: '#f8fafc',
        summary: '#e2e8f0',
      };
    }
    if (level === 2) {
      return {
        background: 'linear-gradient(135deg, #1f2a32, #111b21)',
        border: 'rgba(94, 234, 212, 0.45)',
        glow: '0 22px 34px rgba(94, 234, 212, 0.32)',
        accent: '#5eead4',
        text: '#f5f5f5',
        summary: '#d1fae5',
      };
    }
    if (level === 3) {
      return {
        background: 'linear-gradient(135deg, #2e1f28, #1a1015)',
        border: 'rgba(248, 113, 113, 0.4)',
        glow: '0 18px 30px rgba(248, 113, 113, 0.28)',
        accent: '#fecdd3',
        text: '#fefce8',
        summary: '#fed7aa',
      };
    }
    return {
      background: 'linear-gradient(135deg, #2c2418, #1a150e)',
      border: 'rgba(250, 204, 21, 0.4)',
      glow: '0 16px 28px rgba(251, 191, 36, 0.28)',
      accent: '#fcd34d',
      text: '#fef9c3',
      summary: '#fef3c7',
    };
  })();

  const baseStyle: React.CSSProperties = {
    width: 280,
    minHeight: 0,
    background: palette.background,
    border: `1px solid ${palette.border}`,
    borderRadius: 16,
    padding: '12px 16px',
    paddingRight: '48px',
    fontFamily: `'SF Pro Display', 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`,
    lineHeight: 1.4,
    color: palette.text,
    transition: 'box-shadow 200ms ease, transform 200ms ease, border-color 200ms ease',
    cursor: 'pointer',
    position: 'relative',
    boxShadow: selected ? palette.glow : '0 8px 18px rgba(0,0,0,0.35)',
    borderColor: selected ? '#818cf8' : palette.border,
    display: 'flex',
    flexDirection: 'column',
    gap: 6,
    backdropFilter: 'blur(10px)',
    alignItems: 'center',
    textAlign: 'center',
  };

  const titleStyle: React.CSSProperties = {
    margin: 0,
    fontWeight: 600,
    fontSize: 15,
    color: palette.text,
    letterSpacing: 0.15,
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
    overflow: 'hidden',
    width: '100%',
  };

  const summaryStyle: React.CSSProperties = {
    fontSize: 12.5,
    color: palette.summary,
    opacity: 0.9,
    marginTop: 2,
    width: '100%',
  };

  const tagStyle: React.CSSProperties = {
    display: 'inline-flex',
    alignItems: 'center',
    padding: '1px 7px',
    borderRadius: 999,
    fontSize: 10.5,
    background: 'rgba(255,255,255,0.08)',
    color: palette.accent,
    marginRight: 6,
    marginTop: 4,
  };
  const tagContainerStyle: React.CSSProperties = {
    width: '100%',
    display: 'flex',
    justifyContent: 'center',
    flexWrap: 'wrap',
  };

  const toggleButtonStyle: React.CSSProperties = {
    position: 'absolute',
    right: '-28px',
    top: '50%',
    transform: 'translateY(-50%)',
    width: 28,
    height: 28,
    borderRadius: 999,
    border: '1px solid rgba(148,163,184,0.4)',
    background: '#0b1221',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    boxShadow: '0 4px 12px rgba(15,23,42,0.35)',
    transition: 'all 160ms ease',
  };

  const sourceHandleStyle: React.CSSProperties = {
    position: 'absolute',
    right: '-32px',
    top: '50%',
    transform: 'translateY(-50%)',
    width: 8,
    height: 8,
    background: 'transparent',
    border: 'none',
    pointerEvents: 'none',
  };

  const targetHandleStyle: React.CSSProperties = {
    position: 'absolute',
    left: '-12px',
    top: '50%',
    transform: 'translateY(-50%)',
    width: 8,
    height: 8,
    background: 'transparent',
    border: 'none',
    pointerEvents: 'none',
  };

  return (
    <div
      style={baseStyle}
      onClick={handleClick}
      className="custom-node mindmap-node group"
    >
      {data.hasChildren && (
        <button
          onClick={handleCollapse}
          className="mindmap-node-toggle"
          style={toggleButtonStyle}
        >
          {data.isCollapsed ? (
            <ChevronRight className="w-3.5 h-3.5 text-white/90" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5 text-white/90" />
          )}
        </button>
      )}

      <div style={titleStyle} title={data.title}>
        {truncatedTitle || 'Untitled Node'}
      </div>

      {summaryText && (
        <div
          style={summaryStyle}
          title={summaryText}
          onMouseEnter={() => setIsSummaryHovered(true)}
          onMouseLeave={() => setIsSummaryHovered(false)}
        >
          {truncatedSummary}
          {showSummaryTooltip && (
            <div
              style={{
                position: 'absolute',
                top: 'calc(100% + 10px)',
                left: 0,
                width: 260,
                padding: '12px 14px',
                borderRadius: 14,
                background: '#060b16',
                color: '#f8fafc',
                boxShadow: '0 16px 32px rgba(0,0,0,0.55)',
                opacity: isSummaryHovered ? 1 : 0,
                transform: isSummaryHovered ? 'translateY(0)' : 'translateY(4px)',
                transition: 'opacity 0.16s ease, transform 0.16s ease',
                pointerEvents: isSummaryHovered ? 'auto' : 'none',
                zIndex: 30,
                border: '1px solid rgba(255,255,255,0.08)',
              }}
            >
              <div style={{ fontSize: 12.5, lineHeight: 1.45 }}>
                {summaryText}
              </div>
            </div>
          )}
        </div>
      )}

      {data.tags && data.tags.length > 0 && (
        <div style={tagContainerStyle}>
          {data.tags.slice(0, 2).map((tag: string, index: number) => (
            <span key={`${tag}-${index}`} style={tagStyle}>
              {tag}
            </span>
          ))}
          {data.tags.length > 2 && (
            <span style={tagStyle}>+{data.tags.length - 2}</span>
          )}
        </div>
      )}

      <Handle type="source" position="right" style={sourceHandleStyle} />
      <Handle type="target" position="left" style={targetHandleStyle} />
    </div>
  );
};

export default CustomNode;
