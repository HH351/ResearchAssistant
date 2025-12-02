import { useMemo } from 'react';
import { FileText } from 'lucide-react';

// Level-based color palette matching CustomNode.tsx exactly
export const getLevelPalette = (level: number) => {
  if (level === 1) {
    return {
      background: 'linear-gradient(135deg, #252347, #141327)',
      border: 'rgba(147, 197, 253, 0.5)',
      accent: '#c7d2fe',
      text: '#f8fafc',
      summary: '#e2e8f0',
      iconBg: '#6366f1',
    };
  }
  if (level === 2) {
    return {
      background: 'linear-gradient(135deg, #1f2a32, #111b21)',
      border: 'rgba(94, 234, 212, 0.45)',
      accent: '#5eead4',
      text: '#f5f5f5',
      summary: '#d1fae5',
      iconBg: '#14b8a6',
    };
  }
  if (level === 3) {
    return {
      background: 'linear-gradient(135deg, #2e1f28, #1a1015)',
      border: 'rgba(248, 113, 113, 0.4)',
      accent: '#fecdd3',
      text: '#fefce8',
      summary: '#fed7aa',
      iconBg: '#f87171',
    };
  }
  // Level 4+
  return {
    background: 'linear-gradient(135deg, #2c2418, #1a150e)',
    border: 'rgba(250, 204, 21, 0.4)',
    accent: '#fcd34d',
    text: '#fef9c3',
    summary: '#fef3c7',
    iconBg: '#fbbf24',
  };
};

export interface AnnotationData {
  nodeId: string;
  title: string;
  summary?: string;
  level: number;
  pageNumber: number;
  yPosition: number;
  xCenter: number;
  side: 'left' | 'right';
  bboxes: Array<[number, number, number, number]>;
}

interface PdfAnnotationProps {
  data: AnnotationData;
  isExpanded: boolean;
  onToggle: () => void;
  noteCount?: number;
}

// Simple annotation marker - positioned inside page margins
export const PdfAnnotation = ({ data, isExpanded, onToggle, noteCount = 0 }: PdfAnnotationProps) => {
  const palette = useMemo(() => getLevelPalette(data.level), [data.level]);
  const isRight = data.side === 'right';

  return (
    <div
      className={`absolute cursor-pointer transition-all duration-200 z-20 ${isRight ? 'right-0' : 'left-0'}`}
      style={{ top: data.yPosition }}
      onClick={onToggle}
      title={data.title}
    >
      <div className="relative">
        <div
          className={`w-7 h-7 rounded-lg flex items-center justify-center shadow-lg hover:scale-110 transition-all duration-200 backdrop-blur-sm ${
            isExpanded ? 'ring-2 ring-white/60 scale-110 shadow-xl' : 'opacity-90 hover:opacity-100'
          }`}
          style={{
            background: `linear-gradient(135deg, ${palette.iconBg}, ${palette.iconBg}dd)`,
            border: `1.5px solid ${palette.border}`,
            boxShadow: isExpanded
              ? `0 4px 12px ${palette.iconBg}60, 0 0 0 2px ${palette.iconBg}30`
              : `0 2px 8px rgba(0,0,0,0.3)`,
          }}
        >
          <FileText className="w-4 h-4 text-white drop-shadow-sm" />
        </div>
        {noteCount > 0 && (
          <div
            className="absolute -top-1.5 -right-1.5 min-w-[18px] h-[18px] px-1 rounded-full flex items-center justify-center text-[10px] font-bold text-white shadow-md"
            style={{
              background: 'linear-gradient(135deg, #ef4444, #dc2626)',
              border: '1.5px solid rgba(255,255,255,0.3)',
            }}
          >
            {noteCount > 99 ? '99+' : noteCount}
          </div>
        )}
      </div>
    </div>
  );
};

// Helper to process highlightBoxes into annotation data
export const processAnnotationsForPage = (
  highlightBoxes: Array<{ nodeId: string; page: number; bbox: [number, number, number, number] }>,
  mindmapData: Array<{ node_id?: string | null; id: string; title: string; summary?: string | null; level: number }>,
  pageNumber: number,
  scale: number,
  pageWidth: number = 612
): AnnotationData[] => {
  const pageBoxes = highlightBoxes.filter(box => box.page === pageNumber);
  const nodeBoxesMap = new Map<string, Array<[number, number, number, number]>>();

  for (const box of pageBoxes) {
    const existing = nodeBoxesMap.get(box.nodeId);
    if (existing) {
      existing.push(box.bbox);
    } else {
      nodeBoxesMap.set(box.nodeId, [box.bbox]);
    }
  }

  const annotations: AnnotationData[] = [];

  for (const [nodeId, bboxes] of nodeBoxesMap) {
    const node = mindmapData.find(n => (n.node_id || n.id) === nodeId);
    if (!node) continue;

    const sortedBboxes = [...bboxes].sort((a, b) => a[1] - b[1]);
    const primaryBbox = sortedBboxes[0];
    const xCenter = (primaryBbox[0] + primaryBbox[2]) / 2 / pageWidth;
    const side: 'left' | 'right' = xCenter < 0.5 ? 'left' : 'right';

    annotations.push({
      nodeId,
      title: node.title,
      summary: node.summary || undefined,
      level: node.level,
      pageNumber,
      yPosition: primaryBbox[1] * scale,
      xCenter,
      side,
      bboxes: sortedBboxes,
    });
  }

  annotations.sort((a, b) => a.yPosition - b.yPosition);

  const leftAnnotations = annotations.filter(a => a.side === 'left');
  const rightAnnotations = annotations.filter(a => a.side === 'right');

  const ANNOTATION_HEIGHT = 28;
  const MIN_GAP = 4;

  for (let i = 1; i < leftAnnotations.length; i++) {
    const prev = leftAnnotations[i - 1];
    const curr = leftAnnotations[i];
    const minY = prev.yPosition + ANNOTATION_HEIGHT + MIN_GAP;
    if (curr.yPosition < minY) {
      curr.yPosition = minY;
    }
  }

  for (let i = 1; i < rightAnnotations.length; i++) {
    const prev = rightAnnotations[i - 1];
    const curr = rightAnnotations[i];
    const minY = prev.yPosition + ANNOTATION_HEIGHT + MIN_GAP;
    if (curr.yPosition < minY) {
      curr.yPosition = minY;
    }
  }

  return [...leftAnnotations, ...rightAnnotations].sort((a, b) => a.yPosition - b.yPosition);
};

export default PdfAnnotation;
