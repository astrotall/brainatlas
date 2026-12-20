import type { QuestionFailure } from '../lib/question-failure';
import type { QuestionError } from '../lib/validate-question';

export interface QuestionDraft {
  text: string;
  name: string | null;
  contact: string | null;
  turnstileToken: string;
}

export type AskQuestionHandler = (draft: QuestionDraft) => Promise<void>;

export const QUESTION_STATUS = {
  EDITING: 'editing',
  SENT: 'sent',
  FAILED: 'failed',
} as const;

export type QuestionStatus = (typeof QUESTION_STATUS)[keyof typeof QUESTION_STATUS];

export interface QuestionResult {
  status: QuestionStatus;
  error: QuestionError | null;
  failure: QuestionFailure | null;
  attempts: number;
}

export const INITIAL_QUESTION_RESULT: QuestionResult = {
  status: QUESTION_STATUS.EDITING,
  error: null,
  failure: null,
  attempts: 0,
};
