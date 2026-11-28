import type { Locale } from '@/shared/config';
import type { ReviewError } from '../lib/validate-review';

export interface ReviewDraft {
  rating: number;
  text: string;
  lang: Locale;
}

export type SubmitReviewHandler = (draft: ReviewDraft) => Promise<void>;

export const SUBMIT_STATUS = {
  EDITING: 'editing',
  SENT: 'sent',
  FAILED: 'failed',
} as const;

export type SubmitStatus = (typeof SUBMIT_STATUS)[keyof typeof SUBMIT_STATUS];

export interface SubmitResult {
  status: SubmitStatus;
  error: ReviewError | null;
}

export const INITIAL_SUBMIT_RESULT: SubmitResult = { status: SUBMIT_STATUS.EDITING, error: null };
