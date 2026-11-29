import { QueryClient } from '@tanstack/react-query';
import { ApiError } from '@/shared/api';

const STALE_TIME_MS = 60_000;
const MAX_RETRIES = 2;
const RETRY_BASE_DELAY_MS = 1000;
const RETRY_MAX_DELAY_MS = 8000;

export const shouldRetry = (failureCount: number, error: unknown): boolean =>
  !(error instanceof ApiError && error.isClientError) && failureCount < MAX_RETRIES;

export const retryDelay = (attempt: number): number =>
  Math.min(RETRY_BASE_DELAY_MS * 2 ** attempt, RETRY_MAX_DELAY_MS);

export const createQueryClient = (): QueryClient =>
  new QueryClient({
    defaultOptions: {
      queries: { staleTime: STALE_TIME_MS, retry: shouldRetry, retryDelay },
      mutations: { retry: false },
    },
  });
