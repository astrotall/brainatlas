import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { z } from 'zod';
import {
  REVIEW_NAME_MAX_LENGTH,
  REVIEW_RATING_MAX,
  REVIEW_RATING_MIN,
  REVIEW_TEXT_MAX_LENGTH,
  REVIEW_TEXT_MIN_LENGTH,
} from './review-limits';

const OPENAPI_PATH = join(process.cwd(), '..', '..', '.claude', 'backend', 'openapi.json');

const contractSchema = z.object({
  components: z.object({
    schemas: z.object({
      CreateReviewRequest: z.object({
        properties: z.object({
          rating: z.object({ minimum: z.number(), maximum: z.number() }),
          text: z.object({ minLength: z.number(), maxLength: z.number() }),
          name: z.object({ anyOf: z.array(z.object({ maxLength: z.number().optional() })) }),
        }),
      }),
    }),
  }),
});

describe('review limits', () => {
  it('match the committed API contract', async () => {
    const contract = contractSchema.parse(JSON.parse(await readFile(OPENAPI_PATH, 'utf8')));
    const { rating, text, name } = contract.components.schemas.CreateReviewRequest.properties;

    expect([REVIEW_RATING_MIN, REVIEW_RATING_MAX]).toEqual([rating.minimum, rating.maximum]);
    expect([REVIEW_TEXT_MIN_LENGTH, REVIEW_TEXT_MAX_LENGTH]).toEqual([
      text.minLength,
      text.maxLength,
    ]);
    expect(name.anyOf.map((option) => option.maxLength)).toContain(REVIEW_NAME_MAX_LENGTH);
  });
});
