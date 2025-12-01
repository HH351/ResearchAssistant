/**
 * Tour Tooltip - 步骤提示卡片
 */

import { useEffect, useState, useMemo } from 'react';
import { ChevronLeft, ChevronRight, X, Lightbulb } from 'lucide-react';
import { TourStep } from './types';

interface TourTooltipProps {
  step: TourStep;
  targetRect: DOMRect | null;
  currentIndex: number;
  totalSteps: number;
  isLastStep: boolean;
  onNext: () => void;
  onPrev: () => void;
  onSkip: () => void;
}

export function TourTooltip({
  step,
  targetRect,
  currentIndex,
  totalSteps,
  isLastStep,
  onNext,
  onPrev,
  onSkip,
}: TourTooltipProps) {
  const [isVisible, setIsVisible] = useState(false);

  // Fade in animation
  useEffect(() => {
    setIsVisible(false);
    const timer = setTimeout(() => setIsVisible(true), 50);
    return () => clearTimeout(timer);
  }, [currentIndex]);

  // Calculate tooltip position
  const tooltipStyle = useMemo(() => {
    const tooltipWidth = 360;
    const tooltipHeight = 200; // Approximate
    const margin = 16;
    const arrowSize = 12;

    // Center position (no target)
    if (!targetRect || step.placement === 'center') {
      return {
        position: 'fixed' as const,
        left: '50%',
        top: '50%',
        transform: 'translate(-50%, -50%)',
        maxWidth: '420px',
      };
    }

    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;
    const placement = step.placement || 'bottom';

    let left = 0;
    let top = 0;
    let transform = '';

    switch (placement) {
      case 'top':
        left = targetRect.left + targetRect.width / 2;
        top = targetRect.top - margin - arrowSize;
        transform = 'translateX(-50%) translateY(-100%)';
        break;
      case 'bottom':
        left = targetRect.left + targetRect.width / 2;
        top = targetRect.bottom + margin + arrowSize;
        transform = 'translateX(-50%)';
        break;
      case 'left':
        left = targetRect.left - margin - arrowSize;
        top = targetRect.top + targetRect.height / 2;
        transform = 'translateX(-100%) translateY(-50%)';
        break;
      case 'right':
        left = targetRect.right + margin + arrowSize;
        top = targetRect.top + targetRect.height / 2;
        transform = 'translateY(-50%)';
        break;
    }

    // Boundary checks
    const estimatedRight = left + tooltipWidth / 2;
    const estimatedLeft = left - tooltipWidth / 2;

    if (estimatedRight > viewportWidth - margin) {
      left = viewportWidth - margin - tooltipWidth / 2;
    }
    if (estimatedLeft < margin) {
      left = margin + tooltipWidth / 2;
    }
    if (top < margin) {
      top = margin;
    }
    if (top + tooltipHeight > viewportHeight - margin) {
      top = viewportHeight - margin - tooltipHeight;
    }

    return {
      position: 'fixed' as const,
      left: `${left}px`,
      top: `${top}px`,
      transform,
      maxWidth: `${tooltipWidth}px`,
    };
  }, [targetRect, step.placement]);

  // Arrow position
  const arrowStyle = useMemo(() => {
    if (!targetRect || step.placement === 'center') {
      return null;
    }

    const placement = step.placement || 'bottom';
    const baseStyle = {
      position: 'absolute' as const,
      width: '12px',
      height: '12px',
      background: '#1a1a1e',
      transform: 'rotate(45deg)',
      borderColor: 'rgba(255, 255, 255, 0.08)',
    };

    switch (placement) {
      case 'top':
        return {
          ...baseStyle,
          bottom: '-6px',
          left: '50%',
          marginLeft: '-6px',
          borderRight: '1px solid',
          borderBottom: '1px solid',
        };
      case 'bottom':
        return {
          ...baseStyle,
          top: '-6px',
          left: '50%',
          marginLeft: '-6px',
          borderLeft: '1px solid',
          borderTop: '1px solid',
        };
      case 'left':
        return {
          ...baseStyle,
          right: '-6px',
          top: '50%',
          marginTop: '-6px',
          borderTop: '1px solid',
          borderRight: '1px solid',
        };
      case 'right':
        return {
          ...baseStyle,
          left: '-6px',
          top: '50%',
          marginTop: '-6px',
          borderBottom: '1px solid',
          borderLeft: '1px solid',
        };
      default:
        return null;
    }
  }, [targetRect, step.placement]);

  const isFirstStep = currentIndex === 0;

  return (
    <div
      className={`z-[9999] w-full transition-all duration-300 ${
        isVisible ? 'opacity-100 scale-100' : 'opacity-0 scale-95'
      }`}
      style={tooltipStyle}
    >
      <div
        className="relative bg-dark-surface border border-dark-border-subtle rounded-2xl shadow-2xl overflow-hidden"
        style={{
          boxShadow: '0 24px 48px rgba(0, 0, 0, 0.4), 0 0 0 1px rgba(255, 255, 255, 0.05)',
        }}
      >
        {/* Arrow */}
        {arrowStyle && <div style={arrowStyle} />}

        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-dark-border-subtle">
          <h3 className="text-base font-semibold text-zinc-100">{step.title}</h3>
          <button
            onClick={onSkip}
            className="p-1.5 text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover rounded-lg transition-all duration-200"
            aria-label="关闭引导"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="px-5 py-4">
          <p className="text-sm text-zinc-400 leading-relaxed">{step.content}</p>

          {/* Tip */}
          {step.tip && (
            <div className="mt-3 flex items-start gap-2 px-3 py-2.5 bg-accent-blue/10 border border-accent-blue/20 rounded-lg">
              <Lightbulb className="w-4 h-4 text-accent-blue shrink-0 mt-0.5" />
              <p className="text-xs text-accent-blue/90">{step.tip}</p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between px-5 py-4 bg-dark-elevated/50 border-t border-dark-border-subtle">
          {/* Progress */}
          <div className="flex items-center gap-3">
            <div className="flex gap-1.5">
              {Array.from({ length: totalSteps }).map((_, i) => (
                <div
                  key={i}
                  className={`w-2 h-2 rounded-full transition-all duration-300 ${
                    i === currentIndex
                      ? 'bg-accent-blue w-5'
                      : i < currentIndex
                      ? 'bg-accent-blue/50'
                      : 'bg-zinc-700'
                  }`}
                />
              ))}
            </div>
            <span className="text-xs text-zinc-600">
              {currentIndex + 1} / {totalSteps}
            </span>
          </div>

          {/* Navigation */}
          <div className="flex items-center gap-2">
            {!isFirstStep && (
              <button
                onClick={onPrev}
                className="flex items-center gap-1 px-3 py-1.5 text-sm text-zinc-400 hover:text-zinc-200 hover:bg-dark-hover rounded-lg transition-all duration-200"
              >
                <ChevronLeft className="w-4 h-4" />
                <span>上一步</span>
              </button>
            )}
            <button
              onClick={onNext}
              className="flex items-center gap-1 px-4 py-1.5 bg-accent-blue text-white text-sm font-medium rounded-lg hover:bg-blue-600 transition-all duration-200 shadow-glow-blue/30"
            >
              <span>{isLastStep ? '完成' : '下一步'}</span>
              {!isLastStep && <ChevronRight className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
