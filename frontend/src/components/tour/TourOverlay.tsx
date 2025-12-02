/**
 * Tour Overlay - 蒙层 + Spotlight 高亮效果
 */

import { useEffect, useState } from 'react';

interface TourOverlayProps {
  targetRect: DOMRect | null;
  spotlightPadding?: number;
  disableOverlay?: boolean;
}

export function TourOverlay({ targetRect, spotlightPadding = 8, disableOverlay }: TourOverlayProps) {
  const [isVisible, setIsVisible] = useState(false);

  // Fade in animation
  useEffect(() => {
    const timer = setTimeout(() => setIsVisible(true), 10);
    return () => clearTimeout(timer);
  }, []);

  if (disableOverlay) {
    return null;
  }

  // If no target, show full overlay with center content
  if (!targetRect) {
    return (
      <div
        className={`fixed inset-0 z-[9998] transition-opacity duration-300 ${
          isVisible ? 'opacity-100' : 'opacity-0'
        }`}
        style={{
          background: 'rgba(0, 0, 0, 0.8)',
          backdropFilter: 'blur(4px)',
        }}
      />
    );
  }

  // Calculate spotlight dimensions
  const spotlight = {
    x: targetRect.left - spotlightPadding,
    y: targetRect.top - spotlightPadding,
    width: targetRect.width + spotlightPadding * 2,
    height: targetRect.height + spotlightPadding * 2,
  };

  return (
    <div
      className={`fixed inset-0 z-[9998] pointer-events-none transition-opacity duration-300 ${
        isVisible ? 'opacity-100' : 'opacity-0'
      }`}
    >
      {/* SVG mask for spotlight effect */}
      <svg className="absolute inset-0 w-full h-full" style={{ pointerEvents: 'auto' }}>
        <defs>
          <mask id="tour-spotlight-mask">
            <rect x="0" y="0" width="100%" height="100%" fill="white" />
            <rect
              x={spotlight.x}
              y={spotlight.y}
              width={spotlight.width}
              height={spotlight.height}
              rx="12"
              ry="12"
              fill="black"
            />
          </mask>
          <filter id="tour-blur">
            <feGaussianBlur in="SourceGraphic" stdDeviation="2" />
          </filter>
        </defs>

        {/* Dark overlay with cutout */}
        <rect
          x="0"
          y="0"
          width="100%"
          height="100%"
          fill="rgba(0, 0, 0, 0.75)"
          mask="url(#tour-spotlight-mask)"
          style={{ backdropFilter: 'blur(4px)' }}
        />
      </svg>

      {/* Spotlight border glow */}
      <div
        className="absolute transition-all duration-400 ease-in-out pointer-events-none"
        style={{
          left: spotlight.x,
          top: spotlight.y,
          width: spotlight.width,
          height: spotlight.height,
          borderRadius: '12px',
          boxShadow: `
            0 0 0 2px rgba(59, 130, 246, 0.6),
            0 0 20px rgba(59, 130, 246, 0.4),
            0 0 40px rgba(59, 130, 246, 0.2)
          `,
        }}
      />

      {/* Pulse animation ring */}
      <div
        className="absolute animate-pulse pointer-events-none"
        style={{
          left: spotlight.x - 4,
          top: spotlight.y - 4,
          width: spotlight.width + 8,
          height: spotlight.height + 8,
          borderRadius: '16px',
          border: '2px solid rgba(59, 130, 246, 0.3)',
        }}
      />
    </div>
  );
}
