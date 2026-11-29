import { z } from 'zod';
import { requestJson } from '@/shared/api';
import { API_PATH } from '@/shared/config';
import type { VisitStats } from '../model/visit-stats';

const countSchema = z.number().int().nonnegative();

const statsSchema = z
  .object({ today: countSchema, total: countSchema })
  .refine((stats) => stats.total >= stats.today) satisfies z.ZodType<VisitStats>;

export const fetchVisitStats = (signal?: AbortSignal): Promise<VisitStats> =>
  requestJson({
    url: API_PATH.STATS,
    schema: statsSchema,
    ...(signal === undefined ? {} : { signal }),
  });
