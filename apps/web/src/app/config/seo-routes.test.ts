import { describe, expect, it } from 'vitest';
import { ROUTE, SITE_URL } from '@/shared/config';
import { robots, sitemap } from './seo-routes';

describe('robots.txt', () => {
  it('allows the site, keeps the API out of the index and points at the sitemap', () => {
    expect(robots()).toEqual({
      rules: { userAgent: '*', allow: '/', disallow: '/api/' },
      sitemap: `${SITE_URL}/sitemap.xml`,
    });
  });
});

describe('sitemap.xml', () => {
  it('lists every public page once, as absolute URLs', () => {
    const urls = sitemap().map((entry) => entry.url);

    expect(urls).toEqual(
      [
        ROUTE.ROOT,
        ROUTE.WORKBOOK,
        ROUTE.KIRA,
        ROUTE.LIBRARY,
        ROUTE.ATLAS,
        ROUTE.LICENSES,
        ROUTE.LICENSE_FREESURFER,
        ROUTE.LICENSE_ATLAS_DATA,
        ROUTE.PRIVACY,
      ].map((path) => `${SITE_URL}${path}`),
    );
    expect(new Set(urls).size).toBe(urls.length);
  });
});
