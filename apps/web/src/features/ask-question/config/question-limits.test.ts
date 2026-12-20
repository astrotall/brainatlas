import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { z } from 'zod';
import {
  QUESTION_CONTACT_MAX_LENGTH,
  QUESTION_NAME_MAX_LENGTH,
  QUESTION_TEXT_MAX_LENGTH,
  QUESTION_TEXT_MIN_LENGTH,
} from './question-limits';

const OPENAPI_PATH = join(process.cwd(), '..', '..', '.claude', 'backend', 'openapi.json');

const contractSchema = z.object({
  components: z.object({
    schemas: z.object({
      CreateQuestionRequest: z.object({
        properties: z.object({
          text: z.object({ minLength: z.number(), maxLength: z.number() }),
          name: z.object({ anyOf: z.array(z.object({ maxLength: z.number().optional() })) }),
          contact: z.object({ anyOf: z.array(z.object({ maxLength: z.number().optional() })) }),
        }),
      }),
    }),
  }),
});

describe('question limits', () => {
  it('match the committed API contract', async () => {
    const contract = contractSchema.parse(JSON.parse(await readFile(OPENAPI_PATH, 'utf8')));
    const { text, name, contact } = contract.components.schemas.CreateQuestionRequest.properties;

    expect([QUESTION_TEXT_MIN_LENGTH, QUESTION_TEXT_MAX_LENGTH]).toEqual([
      text.minLength,
      text.maxLength,
    ]);
    expect(name.anyOf.map((option) => option.maxLength)).toContain(QUESTION_NAME_MAX_LENGTH);
    expect(contact.anyOf.map((option) => option.maxLength)).toContain(QUESTION_CONTACT_MAX_LENGTH);
  });
});
