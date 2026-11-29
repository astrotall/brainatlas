import enCommon from './locales/en/common.json';
import enFooter from './locales/en/footer.json';
import enHeader from './locales/en/header.json';
import enHome from './locales/en/home.json';
import enLicenses from './locales/en/licenses.json';
import enQuiz from './locales/en/quiz.json';
import enNotFound from './locales/en/not-found.json';
import enReview from './locales/en/review.json';
import enWorkbook from './locales/en/workbook.json';
import ruCommon from './locales/ru/common.json';
import ruFooter from './locales/ru/footer.json';
import ruHeader from './locales/ru/header.json';
import ruHome from './locales/ru/home.json';
import ruLicenses from './locales/ru/licenses.json';
import ruQuiz from './locales/ru/quiz.json';
import ruNotFound from './locales/ru/not-found.json';
import ruReview from './locales/ru/review.json';
import ruWorkbook from './locales/ru/workbook.json';
import { LOCALE } from '@/shared/config';
import type { Locale } from '@/shared/config';

export const NAMESPACE = {
  COMMON: 'common',
  HEADER: 'header',
  FOOTER: 'footer',
  REVIEW: 'review',
  NOT_FOUND: 'notFound',
  LICENSES: 'licenses',
  QUIZ: 'quiz',
  HOME: 'home',
  WORKBOOK: 'workbook',
} as const;

export type Namespace = (typeof NAMESPACE)[keyof typeof NAMESPACE];

export const DEFAULT_NAMESPACE = NAMESPACE.COMMON;

const ru = {
  [NAMESPACE.COMMON]: ruCommon,
  [NAMESPACE.HEADER]: ruHeader,
  [NAMESPACE.FOOTER]: ruFooter,
  [NAMESPACE.REVIEW]: ruReview,
  [NAMESPACE.NOT_FOUND]: ruNotFound,
  [NAMESPACE.LICENSES]: ruLicenses,
  [NAMESPACE.QUIZ]: ruQuiz,
  [NAMESPACE.HOME]: ruHome,
  [NAMESPACE.WORKBOOK]: ruWorkbook,
};

export type LocaleResources = typeof ru;

export const resources: Readonly<Record<Locale, Record<Namespace, object>>> & {
  readonly [LOCALE.RU]: LocaleResources;
} = {
  [LOCALE.RU]: ru,
  [LOCALE.EN]: {
    [NAMESPACE.COMMON]: enCommon,
    [NAMESPACE.HEADER]: enHeader,
    [NAMESPACE.FOOTER]: enFooter,
    [NAMESPACE.REVIEW]: enReview,
    [NAMESPACE.NOT_FOUND]: enNotFound,
    [NAMESPACE.LICENSES]: enLicenses,
    [NAMESPACE.QUIZ]: enQuiz,
    [NAMESPACE.HOME]: enHome,
    [NAMESPACE.WORKBOOK]: enWorkbook,
  },
};
