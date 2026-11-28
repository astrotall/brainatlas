import type { Locale } from '@/shared/config';
import { normalizeReviewText, validateReview } from '../lib/validate-review';
import type { ReviewInput } from '../lib/validate-review';
import { INITIAL_SUBMIT_RESULT, SUBMIT_STATUS } from './review-draft';
import type { SubmitResult, SubmitReviewHandler } from './review-draft';

export const FORM_INTENT = {
  SUBMIT: 'submit',
  RESET: 'reset',
} as const;

export type FormIntent =
  { kind: typeof FORM_INTENT.SUBMIT; input: ReviewInput } | { kind: typeof FORM_INTENT.RESET };

const send = async (
  onSubmit: SubmitReviewHandler,
  input: ReviewInput,
  lang: Locale,
): Promise<SubmitResult> => {
  const error = validateReview(input);
  if (error !== null) {
    return { status: SUBMIT_STATUS.EDITING, error };
  }
  try {
    await onSubmit({ rating: input.rating, text: normalizeReviewText(input.text), lang });
    return { status: SUBMIT_STATUS.SENT, error: null };
  } catch {
    return { status: SUBMIT_STATUS.FAILED, error: null };
  }
};

export const createSubmitReviewAction =
  (onSubmit: SubmitReviewHandler, lang: Locale) =>
  async (previous: SubmitResult, intent: FormIntent): Promise<SubmitResult> => {
    if (intent.kind === FORM_INTENT.RESET) {
      return INITIAL_SUBMIT_RESULT;
    }
    if (previous.status === SUBMIT_STATUS.SENT) {
      return previous;
    }
    return send(onSubmit, intent.input, lang);
  };
