import { describe, expect, it, vi } from 'vitest';
import { API_ERROR_CODE, ApiError } from '@/shared/api';
import { LOCALE } from '@/shared/config';
import { SUBMIT_FAILURE } from '../lib/submit-failure';
import { REVIEW_ERROR } from '../lib/validate-review';
import { INITIAL_SUBMIT_RESULT, SUBMIT_STATUS } from './review-draft';
import type { SubmitResult, SubmitReviewHandler } from './review-draft';
import { createSubmitReviewAction, FORM_INTENT } from './submit-review-action';
import type { SubmitInput } from './submit-review-action';

const TOKEN = 'XXXX.DUMMY.TOKEN.XXXX';
const VALID: SubmitInput = {
  rating: 5,
  name: ' Анна  ',
  text: '  Понятно и без воды.  ',
  turnstileToken: TOKEN,
};

const submitIntent = (input: SubmitInput = VALID) => ({ kind: FORM_INTENT.SUBMIT, input }) as const;

const result = (patch: Partial<SubmitResult>): SubmitResult => ({
  ...INITIAL_SUBMIT_RESULT,
  ...patch,
});

describe('submit review action', () => {
  it('sends the normalised draft with the token once and counts the attempt', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>().mockResolvedValue();
    const action = createSubmitReviewAction(onSubmit, LOCALE.RU);

    expect(await action(INITIAL_SUBMIT_RESULT, submitIntent())).toEqual(
      result({ status: SUBMIT_STATUS.SENT, attempts: 1 }),
    );
    expect(onSubmit).toHaveBeenCalledExactlyOnceWith({
      rating: 5,
      name: 'Анна',
      text: 'Понятно и без воды.',
      lang: LOCALE.RU,
      turnstileToken: TOKEN,
    });
  });

  it('ignores a queued second submit once the review is sent', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>().mockResolvedValue();
    const action = createSubmitReviewAction(onSubmit, LOCALE.RU);
    const sent = result({ status: SUBMIT_STATUS.SENT, attempts: 1 });

    expect(await action(sent, submitIntent())).toBe(sent);
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('lets the visitor retry after a failed send and counts both attempts', async () => {
    const action = createSubmitReviewAction(
      vi.fn<SubmitReviewHandler>().mockResolvedValue(),
      LOCALE.RU,
    );

    const retried = await action(
      result({ status: SUBMIT_STATUS.FAILED, attempts: 1 }),
      submitIntent(),
    );

    expect(retried).toEqual(result({ status: SUBMIT_STATUS.SENT, attempts: 2 }));
  });

  it('turns an API error into a failure the form can explain', async () => {
    const action = createSubmitReviewAction(
      vi
        .fn<SubmitReviewHandler>()
        .mockRejectedValue(new ApiError(429, API_ERROR_CODE.RATE_LIMITED, [], 125)),
      LOCALE.RU,
    );

    expect(await action(INITIAL_SUBMIT_RESULT, submitIntent())).toEqual(
      result({
        status: SUBMIT_STATUS.FAILED,
        failure: { kind: SUBMIT_FAILURE.RATE_LIMITED, retryAfterMinutes: 3 },
        attempts: 1,
      }),
    );
  });

  it('returns the validation error without calling the API or spending the token', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>();
    const action = createSubmitReviewAction(onSubmit, LOCALE.RU);

    expect(await action(INITIAL_SUBMIT_RESULT, submitIntent({ ...VALID, rating: 0 }))).toEqual(
      result({ error: REVIEW_ERROR.RATING_MISSING }),
    );
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('refuses to send before the Turnstile check has produced a token', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>();
    const action = createSubmitReviewAction(onSubmit, LOCALE.RU);

    expect(
      await action(INITIAL_SUBMIT_RESULT, submitIntent({ ...VALID, turnstileToken: null })),
    ).toEqual(result({ error: REVIEW_ERROR.TURNSTILE_PENDING }));
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('starts over on reset but keeps counting attempts, so an old token is never reused', async () => {
    const action = createSubmitReviewAction(vi.fn<SubmitReviewHandler>(), LOCALE.RU);

    expect(
      await action(result({ status: SUBMIT_STATUS.SENT, attempts: 2 }), {
        kind: FORM_INTENT.RESET,
      }),
    ).toEqual(result({ attempts: 2 }));
  });
});
