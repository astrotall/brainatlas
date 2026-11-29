import { API_PATH } from '@/shared/config';

let isRecorded = false;

export const recordVisit = (): void => {
  if (isRecorded) {
    return;
  }
  isRecorded = true;
  void fetch(API_PATH.VISIT, { method: 'POST', keepalive: true }).catch(() => undefined);
};
