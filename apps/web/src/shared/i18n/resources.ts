import enCommon from './locales/en/common.json';
import enFooter from './locales/en/footer.json';
import enHeader from './locales/en/header.json';
import enLicenses from './locales/en/licenses.json';
import enNotFound from './locales/en/not-found.json';
import enReview from './locales/en/review.json';
import ruCommon from './locales/ru/common.json';
import ruFooter from './locales/ru/footer.json';
import ruHeader from './locales/ru/header.json';
import ruLicenses from './locales/ru/licenses.json';
import ruNotFound from './locales/ru/not-found.json';
import ruReview from './locales/ru/review.json';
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
  LIBRARY: 'library',
  PRIVACY: 'privacy',
  QUESTION: 'question',
} as const;

export type Namespace = (typeof NAMESPACE)[keyof typeof NAMESPACE];

export const DEFAULT_NAMESPACE = NAMESPACE.COMMON;

export const PAGE_NAMESPACES = [
  NAMESPACE.QUIZ,
  NAMESPACE.HOME,
  NAMESPACE.WORKBOOK,
  NAMESPACE.LIBRARY,
  NAMESPACE.PRIVACY,
  NAMESPACE.QUESTION,
] as const;

export type PageNamespace = (typeof PAGE_NAMESPACES)[number];

export type CoreNamespace = Exclude<Namespace, PageNamespace>;

const ru = {
  [NAMESPACE.COMMON]: ruCommon,
  [NAMESPACE.HEADER]: ruHeader,
  [NAMESPACE.FOOTER]: ruFooter,
  [NAMESPACE.REVIEW]: ruReview,
  [NAMESPACE.NOT_FOUND]: ruNotFound,
  [NAMESPACE.LICENSES]: ruLicenses,
};

export type CoreResources = typeof ru;

export type PageBundles = Readonly<Record<Locale, object>>;

export const resources: Readonly<Record<Locale, Record<CoreNamespace, object>>> & {
  readonly [LOCALE.RU]: CoreResources;
} = {
  [LOCALE.RU]: ru,
  [LOCALE.EN]: {
    [NAMESPACE.COMMON]: enCommon,
    [NAMESPACE.HEADER]: enHeader,
    [NAMESPACE.FOOTER]: enFooter,
    [NAMESPACE.REVIEW]: enReview,
    [NAMESPACE.NOT_FOUND]: enNotFound,
    [NAMESPACE.LICENSES]: enLicenses,
  },
};
