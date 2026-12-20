import { startTransition, useActionState, useState } from 'react';
import type { QuestionFailure } from '../lib/question-failure';
import type { QuestionError } from '../lib/validate-question';
import { createAskQuestionAction, QUESTION_INTENT } from './ask-question-action';
import { INITIAL_QUESTION_RESULT } from './question-draft';
import type { AskQuestionHandler, QuestionStatus } from './question-draft';

interface IssuedToken {
  value: string;
  attempt: number;
}

export interface QuestionFormState {
  text: string;
  name: string;
  contact: string;
  error: QuestionError | null;
  failure: QuestionFailure | null;
  status: QuestionStatus;
  isPending: boolean;
  hasToken: boolean;
  turnstileRound: number;
  changeText: (text: string) => void;
  changeName: (name: string) => void;
  changeContact: (contact: string) => void;
  changeToken: (token: string | null) => void;
  submit: () => void;
  reset: () => void;
}

export const useQuestionForm = (onSubmit: AskQuestionHandler): QuestionFormState => {
  const [text, setText] = useState('');
  const [name, setName] = useState('');
  const [contact, setContact] = useState('');
  const [token, setToken] = useState<IssuedToken | null>(null);
  const [isEditedSinceSubmit, setIsEditedSinceSubmit] = useState(false);
  const [result, dispatch, isPending] = useActionState(
    createAskQuestionAction(onSubmit),
    INITIAL_QUESTION_RESULT,
  );
  const currentToken = token?.attempt === result.attempts ? token.value : null;

  return {
    text,
    name,
    contact,
    error: isEditedSinceSubmit ? null : result.error,
    failure: isEditedSinceSubmit ? null : result.failure,
    status: result.status,
    isPending,
    hasToken: currentToken !== null,
    turnstileRound: result.attempts,
    changeText: (value) => {
      setText(value);
      setIsEditedSinceSubmit(true);
    },
    changeName: (value) => {
      setName(value);
      setIsEditedSinceSubmit(true);
    },
    changeContact: (value) => {
      setContact(value);
      setIsEditedSinceSubmit(true);
    },
    changeToken: (value) => {
      setToken(value === null ? null : { value, attempt: result.attempts });
    },
    submit: () => {
      setIsEditedSinceSubmit(false);
      dispatch({
        kind: QUESTION_INTENT.SUBMIT,
        input: { text, name, contact, turnstileToken: currentToken },
      });
    },
    reset: () => {
      setText('');
      setName('');
      setContact('');
      setIsEditedSinceSubmit(false);
      startTransition(() => {
        dispatch({ kind: QUESTION_INTENT.RESET });
      });
    },
  };
};
