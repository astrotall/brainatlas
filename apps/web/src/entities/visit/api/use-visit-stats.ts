import { useQuery } from '@tanstack/react-query';
import type { UseQueryResult } from '@tanstack/react-query';
import { QUERY_KEY } from '@/shared/config';
import type { VisitStats } from '../model/visit-stats';
import { fetchVisitStats } from './fetch-visit-stats';

export const useVisitStats = (): UseQueryResult<VisitStats> =>
  useQuery({
    queryKey: QUERY_KEY.stats.visits,
    queryFn: ({ signal }) => fetchVisitStats(signal),
  });
