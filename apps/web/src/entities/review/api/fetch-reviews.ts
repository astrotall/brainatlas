import { z } from 'zod';
import { requestJson } from '@/shared/api';
import { API_PATH, LOCALES } from '@/shared/config';
import type { Locale } from '@/shared/config';
import type { Review } from '../model/review';

const LANG_PARAM = 'lang';
const REVIEW_RATING_MIN = 1;
const REVIEW_RATING_MAX = 5;

const reviewSchema = z.object({
  id: z.string().min(1),
  rating: z.number().int().min(REVIEW_RATING_MIN).max(REVIEW_RATING_MAX),
  text: z.string(),
  name: z.string().min(1).exactOptional(),
  lang: z.enum(LOCALES),
  translated: z.boolean(),
  createdAt: z.iso.datetime({ offset: true }),
}) satisfies z.ZodType<Review>;

const listSchema = z.object({ items: z.array(z.unknown()) });

export const parseReviews = (items: readonly unknown[]): Review[] =>
  items.flatMap((item) => {
    const result = reviewSchema.safeParse(item);
    return result.success ? [result.data] : [];
  });

export const reviewsUrl = (locale: Locale): string =>
  `${API_PATH.REVIEWS}?${new URLSearchParams({ [LANG_PARAM]: locale }).toString()}`;

export const fetchReviews = async (locale: Locale, signal?: AbortSignal): Promise<Review[]> => {
  const { items } = await requestJson({
    url: reviewsUrl(locale),
    schema: listSchema,
    ...(signal === undefined ? {} : { signal }),
  });
  return parseReviews(items);
};
