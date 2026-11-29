import { z } from 'zod';
import { requestJson } from '@/shared/api';
import type { ApiSchemas } from '@/shared/api';
import { API_PATH } from '@/shared/config';

const createdSchema = z.object({ status: z.literal('pending') });

export type CreateReviewRequest = ApiSchemas['CreateReviewRequest'];

export const postReview = async (body: CreateReviewRequest): Promise<void> => {
  await requestJson({ url: API_PATH.REVIEWS, method: 'POST', body, schema: createdSchema });
};
