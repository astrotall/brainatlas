import { API_ERROR_CODE, ApiError } from '@/shared/api';

export const SUBMIT_FAILURE = {
  LINKS: 'links',
  TOO_SHORT: 'tooShort',
  TOO_LONG: 'tooLong',
  TURNSTILE: 'turnstile',
  RATE_LIMITED: 'rateLimited',
  UNAVAILABLE: 'unavailable',
} as const;

export type SubmitFailureKind = (typeof SUBMIT_FAILURE)[keyof typeof SUBMIT_FAILURE];

export interface SubmitFailure {
  kind: SubmitFailureKind;
  retryAfterMinutes: number | null;
}

const TEXT_FIELD = 'text';
const SECONDS_PER_MINUTE = 60;

const TEXT_REASON_FAILURE: ReadonlyMap<string, SubmitFailureKind> = new Map([
  ['links_not_allowed', SUBMIT_FAILURE.LINKS],
  ['too_short', SUBMIT_FAILURE.TOO_SHORT],
  ['too_long', SUBMIT_FAILURE.TOO_LONG],
]);

const failure = (
  kind: SubmitFailureKind,
  retryAfterMinutes: number | null = null,
): SubmitFailure => ({
  kind,
  retryAfterMinutes,
});

const toMinutes = (seconds: number | null): number | null =>
  seconds === null ? null : Math.max(1, Math.ceil(seconds / SECONDS_PER_MINUTE));

const textFailure = (error: ApiError): SubmitFailureKind => {
  const reasons = error.fields
    .filter((field) => field.field === TEXT_FIELD)
    .map((field) => TEXT_REASON_FAILURE.get(field.reason));
  return reasons.find((reason) => reason !== undefined) ?? SUBMIT_FAILURE.UNAVAILABLE;
};

export const toSubmitFailure = (error: unknown): SubmitFailure => {
  if (!(error instanceof ApiError)) {
    return failure(SUBMIT_FAILURE.UNAVAILABLE);
  }
  if (error.code === API_ERROR_CODE.VALIDATION_FAILED) {
    return failure(textFailure(error));
  }
  if (error.code === API_ERROR_CODE.TURNSTILE_FAILED) {
    return failure(SUBMIT_FAILURE.TURNSTILE);
  }
  if (error.code === API_ERROR_CODE.RATE_LIMITED) {
    return failure(SUBMIT_FAILURE.RATE_LIMITED, toMinutes(error.retryAfterSeconds));
  }
  return failure(SUBMIT_FAILURE.UNAVAILABLE);
};
