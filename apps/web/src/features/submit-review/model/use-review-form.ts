import { startTransition, useActionState, useState } from 'react';
import type { Locale } from '@/shared/config';
import type { SubmitFailure } from '../lib/submit-failure';
import type { ReviewError } from '../lib/validate-review';
import { INITIAL_SUBMIT_RESULT } from './review-draft';
import type { SubmitReviewHandler, SubmitStatus } from './review-draft';
import { createSubmitReviewAction, FORM_INTENT } from './submit-review-action';

const EMPTY_RATING = 0;

interface IssuedToken {
  value: string;
  attempt: number;
}

export interface ReviewFormState {
  rating: number;
  name: string;
  text: string;
  error: ReviewError | null;
  failure: SubmitFailure | null;
  status: SubmitStatus;
  isPending: boolean;
  hasToken: boolean;
  turnstileRound: number;
  changeRating: (rating: number) => void;
  changeName: (name: string) => void;
  changeText: (text: string) => void;
  changeToken: (token: string | null) => void;
  submit: () => void;
  reset: () => void;
}

export const useReviewForm = (onSubmit: SubmitReviewHandler, lang: Locale): ReviewFormState => {
  const [rating, setRating] = useState(EMPTY_RATING);
  const [name, setName] = useState('');
  const [text, setText] = useState('');
  const [token, setToken] = useState<IssuedToken | null>(null);
  const [isEditedSinceSubmit, setIsEditedSinceSubmit] = useState(false);
  const [result, dispatch, isPending] = useActionState(
    createSubmitReviewAction(onSubmit, lang),
    INITIAL_SUBMIT_RESULT,
  );
  const currentToken = token?.attempt === result.attempts ? token.value : null;

  return {
    rating,
    name,
    text,
    error: isEditedSinceSubmit ? null : result.error,
    failure: isEditedSinceSubmit ? null : result.failure,
    status: result.status,
    isPending,
    hasToken: currentToken !== null,
    turnstileRound: result.attempts,
    changeRating: (value) => {
      setRating(value);
      setIsEditedSinceSubmit(true);
    },
    changeName: (value) => {
      setName(value);
      setIsEditedSinceSubmit(true);
    },
    changeText: (value) => {
      setText(value);
      setIsEditedSinceSubmit(true);
    },
    changeToken: (value) => {
      setToken(value === null ? null : { value, attempt: result.attempts });
    },
    submit: () => {
      setIsEditedSinceSubmit(false);
      dispatch({
        kind: FORM_INTENT.SUBMIT,
        input: { rating, name, text, turnstileToken: currentToken },
      });
    },
    reset: () => {
      setRating(EMPTY_RATING);
      setName('');
      setText('');
      setIsEditedSinceSubmit(false);
      startTransition(() => {
        dispatch({ kind: FORM_INTENT.RESET });
      });
    },
  };
};
