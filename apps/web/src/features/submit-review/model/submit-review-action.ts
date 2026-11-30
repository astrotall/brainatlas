import type { Locale } from '@/shared/config';
import { toSubmitFailure } from '../lib/submit-failure';
import {
  normalizeAuthorName,
  normalizeReviewText,
  REVIEW_ERROR,
  validateReview,
} from '../lib/validate-review';
import type { ReviewInput } from '../lib/validate-review';
import { INITIAL_SUBMIT_RESULT, SUBMIT_STATUS } from './review-draft';
import type { SubmitResult, SubmitReviewHandler } from './review-draft';

export const FORM_INTENT = {
  SUBMIT: 'submit',
  RESET: 'reset',
} as const;

export interface SubmitInput extends ReviewInput {
  turnstileToken: string | null;
}

export type FormIntent =
  { kind: typeof FORM_INTENT.SUBMIT; input: SubmitInput } | { kind: typeof FORM_INTENT.RESET };

const send = async (
  onSubmit: SubmitReviewHandler,
  previous: SubmitResult,
  input: SubmitInput,
  lang: Locale,
): Promise<SubmitResult> => {
  const error = validateReview(input);
  if (error !== null || input.turnstileToken === null) {
    return {
      ...previous,
      status: SUBMIT_STATUS.EDITING,
      error: error ?? REVIEW_ERROR.TURNSTILE_PENDING,
      failure: null,
    };
  }
  const attempts = previous.attempts + 1;
  try {
    await onSubmit({
      rating: input.rating,
      name: normalizeAuthorName(input.name),
      text: normalizeReviewText(input.text),
      lang,
      turnstileToken: input.turnstileToken,
    });
    return { status: SUBMIT_STATUS.SENT, error: null, failure: null, attempts };
  } catch (failure) {
    return {
      status: SUBMIT_STATUS.FAILED,
      error: null,
      failure: toSubmitFailure(failure),
      attempts,
    };
  }
};

export const createSubmitReviewAction =
  (onSubmit: SubmitReviewHandler, lang: Locale) =>
  async (previous: SubmitResult, intent: FormIntent): Promise<SubmitResult> => {
    if (intent.kind === FORM_INTENT.RESET) {
      return { ...INITIAL_SUBMIT_RESULT, attempts: previous.attempts };
    }
    if (previous.status === SUBMIT_STATUS.SENT) {
      return previous;
    }
    return send(onSubmit, previous, intent.input, lang);
  };
