import { useEffect } from 'react';
import { recordVisit } from './record-visit';

export const useRecordVisit = (): void => {
  useEffect(() => {
    recordVisit();
  }, []);
};
