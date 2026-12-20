import { API_ERROR_CODE, ApiError, retryAfterMinutes } from '@/shared/api';

export const QUESTION_FAILURE = {
  LINKS: 'links',
  TOO_SHORT: 'tooShort',
  TOO_LONG: 'tooLong',
  NAME_LINKS: 'nameLinks',
  NAME_TOO_LONG: 'nameTooLong',
  NAME_INVALID: 'nameInvalid',
  CONTACT_INVALID: 'contactInvalid',
  CONTACT_TOO_LONG: 'contactTooLong',
  TURNSTILE: 'turnstile',
  RATE_LIMITED: 'rateLimited',
  UNAVAILABLE: 'unavailable',
} as const;

export type QuestionFailureKind = (typeof QUESTION_FAILURE)[keyof typeof QUESTION_FAILURE];

export interface QuestionFailure {
  kind: QuestionFailureKind;
  retryAfterMinutes: number | null;
}

const RATE_LIMITED_STATUS = 429;

const FIELD_REASON_FAILURE: ReadonlyMap<string, ReadonlyMap<string, QuestionFailureKind>> = new Map(
  [
    [
      'text',
      new Map<string, QuestionFailureKind>([
        ['links_not_allowed', QUESTION_FAILURE.LINKS],
        ['too_short', QUESTION_FAILURE.TOO_SHORT],
        ['too_long', QUESTION_FAILURE.TOO_LONG],
      ]),
    ],
    [
      'name',
      new Map<string, QuestionFailureKind>([
        ['links_not_allowed', QUESTION_FAILURE.NAME_LINKS],
        ['too_long', QUESTION_FAILURE.NAME_TOO_LONG],
        ['invalid', QUESTION_FAILURE.NAME_INVALID],
      ]),
    ],
    [
      'contact',
      new Map<string, QuestionFailureKind>([
        ['links_not_allowed', QUESTION_FAILURE.CONTACT_INVALID],
        ['invalid', QUESTION_FAILURE.CONTACT_INVALID],
        ['too_long', QUESTION_FAILURE.CONTACT_TOO_LONG],
      ]),
    ],
  ],
);

const failure = (kind: QuestionFailureKind, minutes: number | null = null): QuestionFailure => ({
  kind,
  retryAfterMinutes: minutes,
});

const validationFailure = (error: ApiError): QuestionFailureKind =>
  error.fields
    .map((field) => FIELD_REASON_FAILURE.get(field.field)?.get(field.reason))
    .find((kind) => kind !== undefined) ?? QUESTION_FAILURE.UNAVAILABLE;

export const toQuestionFailure = (error: unknown): QuestionFailure => {
  if (!(error instanceof ApiError)) {
    return failure(QUESTION_FAILURE.UNAVAILABLE);
  }
  if (error.status === RATE_LIMITED_STATUS || error.code === API_ERROR_CODE.RATE_LIMITED) {
    return failure(QUESTION_FAILURE.RATE_LIMITED, retryAfterMinutes(error));
  }
  if (error.code === API_ERROR_CODE.VALIDATION_FAILED) {
    return failure(validationFailure(error));
  }
  return failure(
    error.code === API_ERROR_CODE.TURNSTILE_FAILED
      ? QUESTION_FAILURE.TURNSTILE
      : QUESTION_FAILURE.UNAVAILABLE,
  );
};
