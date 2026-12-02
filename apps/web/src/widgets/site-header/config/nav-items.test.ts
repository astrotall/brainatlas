import { describe, expect, it } from 'vitest';
import { LOCALE, ROUTE } from '@/shared/config';
import { buildNavItems, homeHref, NAV_KEY } from './nav-items';

describe('header navigation', () => {
  it('uses in-page anchors on the home page, except for the workbook, quiz and library pages', () => {
    expect(buildNavItems(true, LOCALE.RU).map(({ href }) => href)).toEqual([
      '#course',
      ROUTE.WORKBOOK,
      ROUTE.KIRA,
      '#atlas',
      ROUTE.LIBRARY,
      '#reviews',
    ]);
  });

  it('links other pages to the home sections and the atlas page', () => {
    expect(buildNavItems(false, LOCALE.RU)).toEqual([
      { key: NAV_KEY.COURSE, href: `${ROUTE.ROOT}#course` },
      { key: NAV_KEY.WORKBOOK, href: ROUTE.WORKBOOK },
      { key: NAV_KEY.QUIZ, href: ROUTE.KIRA },
      { key: NAV_KEY.ATLAS, href: ROUTE.ATLAS },
      { key: NAV_KEY.LIBRARY, href: ROUTE.LIBRARY },
      { key: NAV_KEY.REVIEWS, href: `${ROUTE.ROOT}#reviews` },
    ]);
  });

  it('keeps English pages in English, except the one shared atlas', () => {
    expect(buildNavItems(false, LOCALE.EN)).toEqual([
      { key: NAV_KEY.COURSE, href: '/en#course' },
      { key: NAV_KEY.WORKBOOK, href: '/en/workbook' },
      { key: NAV_KEY.QUIZ, href: '/en/kira' },
      { key: NAV_KEY.ATLAS, href: ROUTE.ATLAS },
      { key: NAV_KEY.LIBRARY, href: '/en/library' },
      { key: NAV_KEY.REVIEWS, href: '/en#reviews' },
    ]);
    expect(buildNavItems(true, LOCALE.EN).map(({ href }) => href)).toEqual([
      '#course',
      '/en/workbook',
      '/en/kira',
      '#atlas',
      '/en/library',
      '#reviews',
    ]);
  });

  it('sends the logo to the top of the home page or to the home page of its language', () => {
    expect(homeHref(true, LOCALE.RU)).toBe('#top');
    expect(homeHref(false, LOCALE.RU)).toBe(ROUTE.ROOT);
    expect(homeHref(false, LOCALE.EN)).toBe('/en');
  });
});
