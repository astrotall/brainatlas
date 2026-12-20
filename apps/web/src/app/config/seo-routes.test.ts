import { describe, expect, it } from 'vitest';
import { LOCALE, LOCALES, localePath, ROUTE, SITE_URL } from '@/shared/config';
import { robots, sitemap } from './seo-routes';

describe('robots.txt', () => {
  it('allows the site, keeps the API out of the index and points at the sitemap', () => {
    expect(robots()).toEqual({
      rules: { userAgent: '*', allow: '/', disallow: '/api/' },
      sitemap: `${SITE_URL}/sitemap.xml`,
    });
  });
});

const PAGES: readonly string[] = [
  ROUTE.ROOT,
  ROUTE.WORKBOOK,
  ROUTE.KIRA,
  ROUTE.LIBRARY,
  ROUTE.LICENSES,
  ROUTE.LICENSE_FREESURFER,
  ROUTE.LICENSE_ATLAS_DATA,
  ROUTE.PRIVACY,
  ROUTE.PSYCHOLOGIST,
];

describe('sitemap.xml', () => {
  it('lists every page in both languages and the shared atlas once, as absolute URLs', () => {
    const urls = sitemap().map((entry) => entry.url);
    const expected = [
      ...PAGES.flatMap((path) => LOCALES.map((locale) => localePath(path, locale))),
      ROUTE.ATLAS,
    ].map((path) => `${SITE_URL}${path}`);

    expect([...urls].sort()).toEqual([...expected].sort());
    expect(new Set(urls).size).toBe(urls.length);
  });

  it('links each page to its other language', () => {
    const english = sitemap().find((entry) => entry.url === `${SITE_URL}/en/workbook`);

    expect(english?.alternates?.languages).toEqual({
      ru: `${SITE_URL}${ROUTE.WORKBOOK}`,
      en: `${SITE_URL}${localePath(ROUTE.WORKBOOK, LOCALE.EN)}`,
      'x-default': `${SITE_URL}${ROUTE.WORKBOOK}`,
    });
  });
});
