import type { Locale } from './locales';

const REVIEWS = 'reviews';
const LIST = 'list';
const STATS = 'stats';
const VISITS = 'visits';
const QUESTIONS = 'questions';

export const QUERY_KEY = {
  reviews: {
    all: [REVIEWS] as const,
    list: (locale: Locale) => [REVIEWS, LIST, locale] as const,
  },
  stats: {
    visits: [STATS, VISITS] as const,
    questions: [STATS, QUESTIONS] as const,
  },
} as const;
