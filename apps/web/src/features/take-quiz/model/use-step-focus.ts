import { useEffect, useRef } from 'react';
import type { RefObject } from 'react';

export const useStepFocus = (step: number): RefObject<HTMLHeadingElement | null> => {
  const headingRef = useRef<HTMLHeadingElement>(null);
  const focusedStep = useRef(step);

  useEffect(() => {
    if (focusedStep.current !== step) {
      focusedStep.current = step;
      headingRef.current?.focus();
    }
  }, [step]);

  return headingRef;
};
