import { act, renderHook, waitFor } from '@testing-library/react';
import { startTransition } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { LOCALE } from '@/shared/config';
import { SUBMIT_STATUS } from './review-draft';
import type { SubmitReviewHandler } from './review-draft';
import { useReviewForm } from './use-review-form';

describe('useReviewForm', () => {
  it('drops the token as soon as an attempt has used it', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>().mockRejectedValue(new Error('503'));
    const { result } = renderHook(() => useReviewForm(onSubmit, LOCALE.RU));

    act(() => {
      result.current.changeRating(5);
      result.current.changeName('Анна');
      result.current.changeText('Отличный курс, всё понятно.');
      result.current.changeToken('token-1');
    });
    expect(result.current.hasToken).toBe(true);

    act(() => {
      startTransition(result.current.submit);
    });
    await waitFor(() => {
      expect(result.current.status).toBe(SUBMIT_STATUS.FAILED);
    });

    expect(result.current.hasToken).toBe(false);
    expect(result.current.turnstileRound).toBe(1);
  });

  it('keeps the token through a validation error that sent nothing', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>();
    const { result } = renderHook(() => useReviewForm(onSubmit, LOCALE.RU));

    act(() => {
      result.current.changeToken('token-1');
    });
    await act(async () => {
      startTransition(result.current.submit);
      await Promise.resolve();
    });

    expect(result.current.error).not.toBeNull();
    expect(result.current.hasToken).toBe(true);
    expect(onSubmit).not.toHaveBeenCalled();
  });
});
