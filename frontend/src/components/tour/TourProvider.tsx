/**
 * Tour Provider - 用户引导系统的 Context 提供者
 */

import { createContext, useContext, useState, useCallback, useEffect, ReactNode } from 'react';
import { TourContextValue, TourConfig, TourStep, TourState, TourStorage } from './types';
import { TourOverlay } from './TourOverlay';
import { TourTooltip } from './TourTooltip';

const STORAGE_KEY = 'research-assistant-tour';

const TourContext = createContext<TourContextValue | null>(null);

export function useTourContext(): TourContextValue {
  const context = useContext(TourContext);
  if (!context) {
    throw new Error('useTourContext must be used within TourProvider');
  }
  return context;
}

interface TourProviderProps {
  children: ReactNode;
}

export function TourProvider({ children }: TourProviderProps) {
  const [state, setState] = useState<TourState>({
    isActive: false,
    currentStepIndex: 0,
    tourId: null,
  });

  const [currentConfig, setCurrentConfig] = useState<TourConfig | null>(null);
  const [targetRect, setTargetRect] = useState<DOMRect | null>(null);

  // Load storage
  const getStorage = useCallback((): TourStorage => {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      if (stored) {
        return JSON.parse(stored);
      }
    } catch (e) {
      console.warn('Failed to load tour storage:', e);
    }
    return { completedTours: {}, skippedTours: {} };
  }, []);

  // Save storage
  const saveStorage = useCallback((storage: TourStorage) => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(storage));
    } catch (e) {
      console.warn('Failed to save tour storage:', e);
    }
  }, []);

  // Check if tour is completed
  const hasCompletedTour = useCallback((tourId: string): boolean => {
    const storage = getStorage();
    return !!storage.completedTours[tourId] || !!storage.skippedTours[tourId];
  }, [getStorage]);

  // Reset tour completion
  const resetTourCompletion = useCallback((tourId: string) => {
    const storage = getStorage();
    delete storage.completedTours[tourId];
    delete storage.skippedTours[tourId];
    saveStorage(storage);
  }, [getStorage, saveStorage]);

  // Mark tour as completed
  const markTourCompleted = useCallback((tourId: string) => {
    const storage = getStorage();
    storage.completedTours[tourId] = new Date().toISOString();
    saveStorage(storage);
  }, [getStorage, saveStorage]);

  // Mark tour as skipped
  const markTourSkipped = useCallback((tourId: string) => {
    const storage = getStorage();
    storage.skippedTours[tourId] = new Date().toISOString();
    saveStorage(storage);
  }, [getStorage, saveStorage]);

  // Update target element rect
  const updateTargetRect = useCallback(() => {
    if (!currentConfig || !state.isActive) {
      setTargetRect(null);
      return;
    }

    const step = currentConfig.steps[state.currentStepIndex];
    if (!step || step.placement === 'center') {
      setTargetRect(null);
      return;
    }

    const target = document.querySelector(step.target);
    if (target) {
      setTargetRect(target.getBoundingClientRect());
    } else {
      setTargetRect(null);
    }
  }, [currentConfig, state.isActive, state.currentStepIndex]);

  // Update rect on step change and window resize
  useEffect(() => {
    updateTargetRect();

    const handleResize = () => updateTargetRect();
    const handleScroll = () => updateTargetRect();

    window.addEventListener('resize', handleResize);
    window.addEventListener('scroll', handleScroll, true);

    // Also observe DOM changes
    const observer = new MutationObserver(updateTargetRect);
    observer.observe(document.body, { childList: true, subtree: true });

    return () => {
      window.removeEventListener('resize', handleResize);
      window.removeEventListener('scroll', handleScroll, true);
      observer.disconnect();
    };
  }, [updateTargetRect]);

  // Start tour
  const startTour = useCallback((config: TourConfig) => {
    setCurrentConfig(config);
    setState({
      isActive: true,
      currentStepIndex: 0,
      tourId: config.id,
    });
  }, []);

  // Next step
  const nextStep = useCallback(() => {
    if (!currentConfig) return;

    if (state.currentStepIndex < currentConfig.steps.length - 1) {
      setState(prev => ({
        ...prev,
        currentStepIndex: prev.currentStepIndex + 1,
      }));
    } else {
      // Tour completed
      if (state.tourId) {
        markTourCompleted(state.tourId);
      }
      currentConfig.onComplete?.();
      setState({
        isActive: false,
        currentStepIndex: 0,
        tourId: null,
      });
      setCurrentConfig(null);
    }
  }, [currentConfig, state.currentStepIndex, state.tourId, markTourCompleted]);

  // Previous step
  const prevStep = useCallback(() => {
    if (state.currentStepIndex > 0) {
      setState(prev => ({
        ...prev,
        currentStepIndex: prev.currentStepIndex - 1,
      }));
    }
  }, [state.currentStepIndex]);

  // Skip tour
  const skipTour = useCallback(() => {
    if (state.tourId) {
      markTourSkipped(state.tourId);
    }
    currentConfig?.onSkip?.();
    setState({
      isActive: false,
      currentStepIndex: 0,
      tourId: null,
    });
    setCurrentConfig(null);
  }, [currentConfig, state.tourId, markTourSkipped]);

  // End tour (without marking complete/skip)
  const endTour = useCallback(() => {
    setState({
      isActive: false,
      currentStepIndex: 0,
      tourId: null,
    });
    setCurrentConfig(null);
  }, []);

  // Go to specific step
  const goToStep = useCallback((index: number) => {
    if (!currentConfig) return;
    if (index >= 0 && index < currentConfig.steps.length) {
      setState(prev => ({
        ...prev,
        currentStepIndex: index,
      }));
    }
  }, [currentConfig]);

  const currentStep: TourStep | null = currentConfig?.steps[state.currentStepIndex] ?? null;
  const totalSteps = currentConfig?.steps.length ?? 0;
  const isLastStep = state.currentStepIndex === totalSteps - 1;

  const contextValue: TourContextValue = {
    isActive: state.isActive,
    currentStep,
    currentStepIndex: state.currentStepIndex,
    totalSteps,
    tourId: state.tourId,
    startTour,
    nextStep,
    prevStep,
    skipTour,
    endTour,
    goToStep,
    hasCompletedTour,
    resetTourCompletion,
  };

  return (
    <TourContext.Provider value={contextValue}>
      {children}

      {/* Tour UI */}
      {state.isActive && currentStep && (
        <>
          <TourOverlay
            targetRect={targetRect}
            spotlightPadding={currentStep.spotlightPadding ?? 8}
            disableOverlay={currentStep.disableOverlay}
          />
          <TourTooltip
            step={currentStep}
            targetRect={targetRect}
            currentIndex={state.currentStepIndex}
            totalSteps={totalSteps}
            isLastStep={isLastStep}
            onNext={nextStep}
            onPrev={prevStep}
            onSkip={skipTour}
          />
        </>
      )}
    </TourContext.Provider>
  );
}

export { TourContext };
