import { localePath, ROUTE, SECTION_ID, toSectionAnchor } from '@/shared/config';
import type { Locale, SectionId } from '@/shared/config';

export const NAV_KEY = {
  COURSE: 'course',
  WORKBOOK: 'workbook',
  QUIZ: 'quiz',
  ATLAS: 'atlas',
  LIBRARY: 'library',
  REVIEWS: 'reviews',
} as const;

export type NavKey = (typeof NAV_KEY)[keyof typeof NAV_KEY];

interface NavTarget {
  key: NavKey;
  section?: SectionId;
  pageHref: string;
}

const homeSection = (section: SectionId): string => `${ROUTE.ROOT}${toSectionAnchor(section)}`;

const NAV_TARGETS: readonly NavTarget[] = [
  { key: NAV_KEY.COURSE, section: SECTION_ID.COURSE, pageHref: homeSection(SECTION_ID.COURSE) },
  { key: NAV_KEY.WORKBOOK, pageHref: ROUTE.WORKBOOK },
  { key: NAV_KEY.QUIZ, pageHref: ROUTE.KIRA },
  { key: NAV_KEY.ATLAS, section: SECTION_ID.ATLAS, pageHref: ROUTE.ATLAS },
  { key: NAV_KEY.LIBRARY, pageHref: ROUTE.LIBRARY },
  { key: NAV_KEY.REVIEWS, section: SECTION_ID.REVIEWS, pageHref: homeSection(SECTION_ID.REVIEWS) },
];

export interface NavItem {
  key: NavKey;
  href: string;
}

export const buildNavItems = (isHome: boolean, locale: Locale): NavItem[] =>
  NAV_TARGETS.map(({ key, section, pageHref }) => ({
    key,
    href: isHome && section !== undefined ? toSectionAnchor(section) : localePath(pageHref, locale),
  }));

export const homeHref = (isHome: boolean, locale: Locale): string =>
  isHome ? toSectionAnchor(SECTION_ID.TOP) : localePath(ROUTE.ROOT, locale);

export const HEADER_FLOAT_OFFSET_PX = 80;
