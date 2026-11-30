'use client';

import { useEffect } from 'react';
import { useWorkbookStore } from './workbook-store';

export const useWorkbookSync = (): void => {
  const hydrate = useWorkbookStore((state) => state.hydrate);

  useEffect(() => {
    hydrate();
  }, [hydrate]);
};
