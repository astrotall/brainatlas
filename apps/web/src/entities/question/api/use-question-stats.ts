import { useQuery } from '@tanstack/react-query';
import type { UseQueryResult } from '@tanstack/react-query';
import { QUERY_KEY } from '@/shared/config';
import type { QuestionStats } from '../model/question-stats';
import { fetchQuestionStats } from './fetch-question-stats';

export const useQuestionStats = (): UseQueryResult<QuestionStats> =>
  useQuery({
    queryKey: QUERY_KEY.stats.questions,
    queryFn: ({ signal }) => fetchQuestionStats(signal),
  });
