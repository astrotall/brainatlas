import type { Locale } from './locales';

const REVIEWS = 'reviews';
const LIST = 'list';

export const QUERY_KEY = {
  reviews: {
    all: [REVIEWS] as const,
    list: (locale: Locale) => [REVIEWS, LIST, locale] as const,
  },
} as const;
