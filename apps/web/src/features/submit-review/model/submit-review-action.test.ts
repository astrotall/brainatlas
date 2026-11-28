import { describe, expect, it, vi } from 'vitest';
import { LOCALE } from '@/shared/config';
import { REVIEW_ERROR } from '../lib/validate-review';
import { INITIAL_SUBMIT_RESULT, SUBMIT_STATUS } from './review-draft';
import type { SubmitReviewHandler } from './review-draft';
import { createSubmitReviewAction, FORM_INTENT } from './submit-review-action';

const VALID = { rating: 5, text: '  Понятно и без воды.  ' };

const submitIntent = (input = VALID) => ({ kind: FORM_INTENT.SUBMIT, input }) as const;

describe('submit review action', () => {
  it('sends the normalised draft once and reports it sent', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>().mockResolvedValue();
    const action = createSubmitReviewAction(onSubmit, LOCALE.RU);

    const result = await action(INITIAL_SUBMIT_RESULT, submitIntent());

    expect(result).toEqual({ status: SUBMIT_STATUS.SENT, error: null });
    expect(onSubmit).toHaveBeenCalledExactlyOnceWith({
      rating: 5,
      text: 'Понятно и без воды.',
      lang: LOCALE.RU,
    });
  });

  it('ignores a queued second submit once the review is sent', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>().mockResolvedValue();
    const action = createSubmitReviewAction(onSubmit, LOCALE.RU);
    const sent = { status: SUBMIT_STATUS.SENT, error: null };

    expect(await action(sent, submitIntent())).toBe(sent);
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('lets the visitor retry after a failed send', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>().mockResolvedValue();
    const action = createSubmitReviewAction(onSubmit, LOCALE.RU);

    const result = await action({ status: SUBMIT_STATUS.FAILED, error: null }, submitIntent());

    expect(result.status).toBe(SUBMIT_STATUS.SENT);
  });

  it('reports a failed send without throwing', async () => {
    const action = createSubmitReviewAction(
      vi.fn<SubmitReviewHandler>().mockRejectedValue(new Error('503')),
      LOCALE.RU,
    );

    expect(await action(INITIAL_SUBMIT_RESULT, submitIntent())).toEqual({
      status: SUBMIT_STATUS.FAILED,
      error: null,
    });
  });

  it('returns the validation error without calling the API', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>();
    const action = createSubmitReviewAction(onSubmit, LOCALE.RU);

    const result = await action(
      INITIAL_SUBMIT_RESULT,
      submitIntent({ rating: 0, text: VALID.text }),
    );

    expect(result).toEqual({ status: SUBMIT_STATUS.EDITING, error: REVIEW_ERROR.RATING_MISSING });
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('starts over on reset, even after a send', async () => {
    const action = createSubmitReviewAction(vi.fn<SubmitReviewHandler>(), LOCALE.RU);

    expect(
      await action({ status: SUBMIT_STATUS.SENT, error: null }, { kind: FORM_INTENT.RESET }),
    ).toBe(INITIAL_SUBMIT_RESULT);
  });
});
