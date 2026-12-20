import { z } from 'zod';
import { requestJson } from '@/shared/api';
import type { ApiSchemas } from '@/shared/api';
import { API_PATH } from '@/shared/config';
import type { QuestionDraft } from '../model/question-draft';

const deliveredSchema = z.object({ status: z.literal('delivered') });

export type CreateQuestionRequest = ApiSchemas['CreateQuestionRequest'];

const toRequest = ({
  text,
  name,
  contact,
  turnstileToken,
}: QuestionDraft): CreateQuestionRequest => ({
  text,
  turnstileToken,
  ...(name === null ? {} : { name }),
  ...(contact === null ? {} : { contact }),
});

export const postQuestion = async (draft: QuestionDraft): Promise<void> => {
  await requestJson({
    url: API_PATH.QUESTIONS,
    method: 'POST',
    body: toRequest(draft),
    schema: deliveredSchema,
  });
};
