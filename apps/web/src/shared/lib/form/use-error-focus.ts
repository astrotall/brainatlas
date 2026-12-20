'use client';

import { useEffect } from 'react';

export const useErrorFocus = (fieldId: string | null, isSubmitting: boolean): void => {
  useEffect(() => {
    if (fieldId !== null && !isSubmitting) {
      document.getElementById(fieldId)?.focus();
    }
  }, [fieldId, isSubmitting]);
};
