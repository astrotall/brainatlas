import { startTransition, useActionState, useState } from 'react';
import type { Locale } from '@/shared/config';
import type { ReviewError } from '../lib/validate-review';
import { INITIAL_SUBMIT_RESULT } from './review-draft';
import type { SubmitReviewHandler, SubmitStatus } from './review-draft';
import { createSubmitReviewAction, FORM_INTENT } from './submit-review-action';

const EMPTY_RATING = 0;

export interface ReviewFormState {
  rating: number;
  text: string;
  error: ReviewError | null;
  status: SubmitStatus;
  isPending: boolean;
  changeRating: (rating: number) => void;
  changeText: (text: string) => void;
  submit: () => void;
  reset: () => void;
}

export const useReviewForm = (onSubmit: SubmitReviewHandler, lang: Locale): ReviewFormState => {
  const [rating, setRating] = useState(EMPTY_RATING);
  const [text, setText] = useState('');
  const [isEditedSinceSubmit, setIsEditedSinceSubmit] = useState(false);
  const [result, dispatch, isPending] = useActionState(
    createSubmitReviewAction(onSubmit, lang),
    INITIAL_SUBMIT_RESULT,
  );

  return {
    rating,
    text,
    error: isEditedSinceSubmit ? null : result.error,
    status: result.status,
    isPending,
    changeRating: (value) => {
      setRating(value);
      setIsEditedSinceSubmit(true);
    },
    changeText: (value) => {
      setText(value);
      setIsEditedSinceSubmit(true);
    },
    submit: () => {
      setIsEditedSinceSubmit(false);
      dispatch({ kind: FORM_INTENT.SUBMIT, input: { rating, text } });
    },
    reset: () => {
      setRating(EMPTY_RATING);
      setText('');
      setIsEditedSinceSubmit(false);
      startTransition(() => {
        dispatch({ kind: FORM_INTENT.RESET });
      });
    },
  };
};
