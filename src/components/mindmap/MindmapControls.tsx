
import { ZoomIn, ZoomOut, Home, ChevronUp, ChevronDown } from 'lucide-react';

interface MindmapControlsProps {
  zoomLevel: number;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onReset: () => void;
  onCollapseAll?: () => void;
  onExpandAll?: () => void;
}

export const MindmapControls = ({
  zoomLevel,
  onZoomIn,
  onZoomOut,
  onReset,
  onCollapseAll,
  onExpandAll,
}: MindmapControlsProps) => {
  const zoomPercent = Math.round(zoomLevel * 100);

  return (
    <div className="absolute top-4 right-4 z-10 bg-white rounded-lg shadow-md p-2 flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <button
          onClick={onZoomOut}
          className="p-2 rounded hover:bg-gray-100 transition-colors"
          title="Zoom Out"
        >
          <ZoomOut className="w-4 h-4 text-gray-700" />
        </button>
        <span className="text-sm font-mono text-gray-700 min-w-[50px] text-center">
          {zoomPercent}%
        </span>
        <button
          onClick={onZoomIn}
          className="p-2 rounded hover:bg-gray-100 transition-colors"
          title="Zoom In"
        >
          <ZoomIn className="w-4 h-4 text-gray-700" />
        </button>
        <button
          onClick={onReset}
          className="p-2 rounded hover:bg-gray-100 transition-colors"
          title="Reset Zoom"
        >
          <Home className="w-4 h-4 text-gray-700" />
        </button>
      </div>
      {onCollapseAll && onExpandAll && (
        <div className="flex items-center gap-2 pt-2 border-t border-gray-200">
          <button
            onClick={onCollapseAll}
            className="px-2 py-1 text-xs rounded hover:bg-gray-100 transition-colors"
          >
            Collapse All
          </button>
          <button
            onClick={onExpandAll}
            className="px-2 py-1 text-xs rounded hover:bg-gray-100 transition-colors"
          >
            Expand All
          </button>
        </div>
      )}
    </div>
  );
};
