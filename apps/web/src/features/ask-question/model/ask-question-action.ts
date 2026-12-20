import { normalizeText } from '@/shared/lib';
import { toQuestionFailure } from '../lib/question-failure';
import { QUESTION_ERROR, toOptionalName, validateQuestion } from '../lib/validate-question';
import type { QuestionInput } from '../lib/validate-question';
import { INITIAL_QUESTION_RESULT, QUESTION_STATUS } from './question-draft';
import type { AskQuestionHandler, QuestionResult } from './question-draft';

export const QUESTION_INTENT = {
  SUBMIT: 'submit',
  RESET: 'reset',
} as const;

export interface QuestionSubmitInput extends QuestionInput {
  turnstileToken: string | null;
}

export type QuestionIntent =
  | { kind: typeof QUESTION_INTENT.SUBMIT; input: QuestionSubmitInput }
  | { kind: typeof QUESTION_INTENT.RESET };

const send = async (
  onSubmit: AskQuestionHandler,
  previous: QuestionResult,
  input: QuestionSubmitInput,
): Promise<QuestionResult> => {
  const error = validateQuestion(input);
  if (error !== null || input.turnstileToken === null) {
    return {
      ...previous,
      status: QUESTION_STATUS.EDITING,
      error: error ?? QUESTION_ERROR.TURNSTILE_PENDING,
      failure: null,
    };
  }
  const attempts = previous.attempts + 1;
  try {
    await onSubmit({
      text: normalizeText(input.text),
      name: toOptionalName(input.name),
      contact: toOptionalName(input.contact),
      turnstileToken: input.turnstileToken,
    });
    return { status: QUESTION_STATUS.SENT, error: null, failure: null, attempts };
  } catch (failure) {
    return {
      status: QUESTION_STATUS.FAILED,
      error: null,
      failure: toQuestionFailure(failure),
      attempts,
    };
  }
};

export const createAskQuestionAction =
  (onSubmit: AskQuestionHandler) =>
  async (previous: QuestionResult, intent: QuestionIntent): Promise<QuestionResult> => {
    if (intent.kind === QUESTION_INTENT.RESET) {
      return { ...INITIAL_QUESTION_RESULT, attempts: previous.attempts };
    }
    if (previous.status === QUESTION_STATUS.SENT) {
      return previous;
    }
    return send(onSubmit, previous, intent.input);
  };
