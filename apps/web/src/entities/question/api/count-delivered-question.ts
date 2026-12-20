import type { QueryClient } from '@tanstack/react-query';
import { QUERY_KEY } from '@/shared/config';
import type { QuestionStats } from '../model/question-stats';

export const countDeliveredQuestion = (queryClient: QueryClient): void => {
  queryClient.setQueryData<QuestionStats>(QUERY_KEY.stats.questions, (stats) =>
    stats === undefined ? stats : { total: stats.total + 1 },
  );
};
