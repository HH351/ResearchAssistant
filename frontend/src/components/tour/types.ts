/**
 * Tour 用户引导系统类型定义
 */

export interface TourStep {
  id: string;
  target: string; // CSS selector for the target element
  title: string;
  content: string;
  tip?: string; // Optional tip/example
  placement?: 'top' | 'bottom' | 'left' | 'right' | 'center';
  spotlightPadding?: number;
  disableOverlay?: boolean;
}

export interface TourConfig {
  id: string;
  steps: TourStep[];
  onComplete?: () => void;
  onSkip?: () => void;
}

export interface TourState {
  isActive: boolean;
  currentStepIndex: number;
  tourId: string | null;
}

export interface TourContextValue {
  // State
  isActive: boolean;
  currentStep: TourStep | null;
  currentStepIndex: number;
  totalSteps: number;
  tourId: string | null;

  // Actions
  startTour: (config: TourConfig) => void;
  nextStep: () => void;
  prevStep: () => void;
  skipTour: () => void;
  endTour: () => void;
  goToStep: (index: number) => void;

  // Completion tracking
  hasCompletedTour: (tourId: string) => boolean;
  resetTourCompletion: (tourId: string) => void;
}

export interface TourStorage {
  completedTours: Record<string, string>; // tourId -> completedAt timestamp
  skippedTours: Record<string, string>;
}
