import { z } from 'zod';
import { requestJson } from '@/shared/api';
import { API_PATH } from '@/shared/config';
import type { QuestionStats } from '../model/question-stats';

const statsSchema = z.object({
  total: z.number().int().nonnegative(),
}) satisfies z.ZodType<QuestionStats>;

export const fetchQuestionStats = (signal?: AbortSignal): Promise<QuestionStats> =>
  requestJson({
    url: API_PATH.QUESTION_STATS,
    schema: statsSchema,
    ...(signal === undefined ? {} : { signal }),
  });
