import type { z } from 'zod';
import { API_ERROR_CODE, ApiError, readApiError } from './api-error';

const JSON_CONTENT_TYPE = 'application/json';

export interface JsonRequest<Schema extends z.ZodType> {
  url: string;
  schema: Schema;
  method?: 'GET' | 'POST';
  body?: unknown;
  signal?: AbortSignal;
}

const toInit = <Schema extends z.ZodType>({
  method = 'GET',
  body,
  signal,
}: JsonRequest<Schema>): RequestInit => ({
  method,
  headers:
    body === undefined
      ? { Accept: JSON_CONTENT_TYPE }
      : { Accept: JSON_CONTENT_TYPE, 'Content-Type': JSON_CONTENT_TYPE },
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  ...(signal === undefined ? {} : { signal }),
});

export const requestJson = async <Schema extends z.ZodType>(
  request: JsonRequest<Schema>,
): Promise<z.infer<Schema>> => {
  const response = await fetch(request.url, toInit(request));
  if (!response.ok) {
    throw await readApiError(response);
  }
  const parsed = request.schema.safeParse(await response.json().catch(() => null));
  if (!parsed.success) {
    throw new ApiError(response.status, API_ERROR_CODE.UNKNOWN);
  }
  return parsed.data;
};
