import { useQuery } from '@tanstack/react-query';
import type { UseQueryResult } from '@tanstack/react-query';
import { QUERY_KEY } from '@/shared/config';
import type { Locale } from '@/shared/config';
import type { Review } from '../model/review';
import { fetchReviews } from './fetch-reviews';

export const useReviews = (locale: Locale): UseQueryResult<Review[]> =>
  useQuery({
    queryKey: QUERY_KEY.reviews.list(locale),
    queryFn: ({ signal }) => fetchReviews(locale, signal),
  });
