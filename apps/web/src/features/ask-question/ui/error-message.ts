import type { TFunction } from 'i18next';
import {
  QUESTION_CONTACT_MAX_LENGTH,
  QUESTION_NAME_MAX_LENGTH,
  QUESTION_TEXT_MAX_LENGTH,
  QUESTION_TEXT_MIN_LENGTH,
} from '../config/question-limits';
import { QUESTION_FAILURE } from '../lib/question-failure';
import type { QuestionFailure, QuestionFailureKind } from '../lib/question-failure';
import { QUESTION_ERROR } from '../lib/validate-question';
import type { QuestionError } from '../lib/validate-question';

type QuestionT = TFunction<'question'>;

export const QUESTION_FIELD = {
  TEXT: 'text',
  NAME: 'name',
  CONTACT: 'contact',
} as const;

export type QuestionField = (typeof QUESTION_FIELD)[keyof typeof QUESTION_FIELD];

const validationMessage = (t: QuestionT, error: QuestionError): string => {
  switch (error) {
    case QUESTION_ERROR.TEXT_TOO_SHORT:
      return t('errors.textTooShort', { count: QUESTION_TEXT_MIN_LENGTH });
    case QUESTION_ERROR.TEXT_TOO_LONG:
      return t('errors.textTooLong', { count: QUESTION_TEXT_MAX_LENGTH });
    case QUESTION_ERROR.NAME_TOO_LONG:
      return t('errors.nameTooLong', { count: QUESTION_NAME_MAX_LENGTH });
    case QUESTION_ERROR.CONTACT_TOO_LONG:
      return t('errors.contactTooLong', { count: QUESTION_CONTACT_MAX_LENGTH });
    case QUESTION_ERROR.CONTACT_INVALID:
      return t('errors.contactInvalid');
    case QUESTION_ERROR.TURNSTILE_PENDING:
      return t('errors.turnstilePending');
  }
};

const QUESTION_ERRORS: readonly string[] = Object.values(QUESTION_ERROR);

const isQuestionError = (kind: QuestionFailureKind): kind is QuestionFailureKind & QuestionError =>
  QUESTION_ERRORS.includes(kind);

const failureMessage = (t: QuestionT, failure: QuestionFailure): string => {
  if (isQuestionError(failure.kind)) {
    return validationMessage(t, failure.kind);
  }
  switch (failure.kind) {
    case QUESTION_FAILURE.LINKS:
      return t('errors.linksNotAllowed');
    case QUESTION_FAILURE.TOO_SHORT:
      return t('errors.textTooShortAfterCleanup', { count: QUESTION_TEXT_MIN_LENGTH });
    case QUESTION_FAILURE.TOO_LONG:
      return t('errors.textTooLong', { count: QUESTION_TEXT_MAX_LENGTH });
    case QUESTION_FAILURE.NAME_LINKS:
      return t('errors.nameLinksNotAllowed');
    case QUESTION_FAILURE.NAME_INVALID:
      return t('errors.nameInvalid');
    case QUESTION_FAILURE.TURNSTILE:
      return t('errors.turnstileFailed');
    case QUESTION_FAILURE.RATE_LIMITED:
      return failure.retryAfterMinutes === null
        ? t('errors.rateLimitedLater')
        : t('errors.rateLimited', { count: failure.retryAfterMinutes });
    case QUESTION_FAILURE.UNAVAILABLE:
      return t('errors.failed');
  }
};

export const questionErrorMessage = (
  t: QuestionT,
  error: QuestionError | null,
  failure: QuestionFailure | null,
): string | null => {
  if (error !== null) {
    return validationMessage(t, error);
  }
  return failure === null ? null : failureMessage(t, failure);
};

const NAME_REASONS: readonly (QuestionError | QuestionFailureKind)[] = [
  QUESTION_ERROR.NAME_TOO_LONG,
  QUESTION_FAILURE.NAME_LINKS,
  QUESTION_FAILURE.NAME_TOO_LONG,
  QUESTION_FAILURE.NAME_INVALID,
];

const CONTACT_REASONS: readonly (QuestionError | QuestionFailureKind)[] = [
  QUESTION_ERROR.CONTACT_TOO_LONG,
  QUESTION_ERROR.CONTACT_INVALID,
  QUESTION_FAILURE.CONTACT_INVALID,
  QUESTION_FAILURE.CONTACT_TOO_LONG,
];

const TEXT_REASONS: readonly (QuestionError | QuestionFailureKind)[] = [
  QUESTION_ERROR.TEXT_TOO_SHORT,
  QUESTION_ERROR.TEXT_TOO_LONG,
  QUESTION_FAILURE.LINKS,
  QUESTION_FAILURE.TOO_SHORT,
  QUESTION_FAILURE.TOO_LONG,
];

export const questionErrorField = (
  error: QuestionError | null,
  failure: QuestionFailure | null,
): QuestionField | null => {
  const reason = error ?? failure?.kind ?? null;
  if (reason === null) {
    return null;
  }
  if (NAME_REASONS.includes(reason)) {
    return QUESTION_FIELD.NAME;
  }
  if (CONTACT_REASONS.includes(reason)) {
    return QUESTION_FIELD.CONTACT;
  }
  return TEXT_REASONS.includes(reason) ? QUESTION_FIELD.TEXT : null;
};
