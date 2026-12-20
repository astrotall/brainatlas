import { z } from 'zod';

export const API_ERROR_CODE = {
  VALIDATION_FAILED: 'validation_failed',
  TURNSTILE_FAILED: 'turnstile_failed',
  RATE_LIMITED: 'rate_limited',
  SERVICE_UNAVAILABLE: 'service_unavailable',
  UNKNOWN: 'unknown',
} as const;

export type ApiErrorCode = (typeof API_ERROR_CODE)[keyof typeof API_ERROR_CODE];

export interface ApiErrorField {
  field: string;
  reason: string;
}

const KNOWN_CODES: readonly ApiErrorCode[] = Object.values(API_ERROR_CODE);

const envelopeSchema = z.object({
  error: z.object({
    code: z.string(),
    fields: z
      .array(z.object({ field: z.string(), reason: z.string() }))
      .optional()
      .catch(undefined),
  }),
});

const RETRY_AFTER_HEADER = 'Retry-After';
const RETRY_AFTER_PATTERN = /^\d{1,9}$/u;

const toCode = (code: string): ApiErrorCode =>
  KNOWN_CODES.find((known) => known === code) ?? API_ERROR_CODE.UNKNOWN;

export class ApiError extends Error {
  readonly status: number;
  readonly code: ApiErrorCode;
  readonly fields: readonly ApiErrorField[];
  readonly retryAfterSeconds: number | null;

  constructor(
    status: number,
    code: ApiErrorCode,
    fields: readonly ApiErrorField[] = [],
    retryAfterSeconds: number | null = null,
  ) {
    super(code);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.fields = fields;
    this.retryAfterSeconds = retryAfterSeconds;
  }

  get isClientError(): boolean {
    return this.status >= 400 && this.status < 500;
  }
}

const SECONDS_PER_MINUTE = 60;

export const retryAfterMinutes = (error: ApiError): number | null =>
  error.retryAfterSeconds === null
    ? null
    : Math.max(1, Math.ceil(error.retryAfterSeconds / SECONDS_PER_MINUTE));

const parseRetryAfter = (value: string | null): number | null => {
  const trimmed = value?.trim() ?? '';
  return RETRY_AFTER_PATTERN.test(trimmed) ? Number(trimmed) : null;
};

const readJson = async (response: Response): Promise<unknown> => {
  try {
    return await response.json();
  } catch {
    return null;
  }
};

export const readApiError = async (response: Response): Promise<ApiError> => {
  const envelope = envelopeSchema.safeParse(await readJson(response));
  const retryAfter = parseRetryAfter(response.headers.get(RETRY_AFTER_HEADER));
  if (!envelope.success) {
    return new ApiError(response.status, API_ERROR_CODE.UNKNOWN, [], retryAfter);
  }
  const { code, fields = [] } = envelope.data.error;
  return new ApiError(response.status, toCode(code), fields, retryAfter);
};
