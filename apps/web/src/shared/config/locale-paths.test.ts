import { describe, expect, it } from 'vitest';
import { localePath, LOCALIZED_ROUTES, splitLocalePath } from './locale-paths';
import { LOCALE } from './locales';
import { ROUTE } from './routes';

describe('localePath', () => {
  it.each(LOCALIZED_ROUTES)('keeps the Russian page %s at its own address', (route) => {
    expect(localePath(route, LOCALE.RU)).toBe(route);
  });

  it.each([
    [ROUTE.ROOT, '/en'],
    [ROUTE.WORKBOOK, '/en/workbook'],
    [ROUTE.LICENSE_FREESURFER, '/en/licenses/freesurfer'],
    ['/#reviews', '/en#reviews'],
    ['/library#atlases', '/en/library#atlases'],
  ])('puts %s under /en', (route, expected) => {
    expect(localePath(route, LOCALE.EN)).toBe(expected);
  });

  it.each([ROUTE.ATLAS, '/api/reviews', '#top', 'https://t.me/x', '/unknown'])(
    'leaves %s alone, it has one address for both languages',
    (href) => {
      expect(localePath(href, LOCALE.EN)).toBe(href);
    },
  );
});

describe('splitLocalePath', () => {
  it.each([
    ['/', LOCALE.RU, '/'],
    ['/workbook', LOCALE.RU, '/workbook'],
    ['/en', LOCALE.EN, '/'],
    ['/en/', LOCALE.EN, '/'],
    ['/en/licenses/atlas-data', LOCALE.EN, '/licenses/atlas-data'],
    ['/english', LOCALE.RU, '/english'],
    ['/enx/workbook', LOCALE.RU, '/enx/workbook'],
  ])('reads %s as %s %s', (pathname, locale, path) => {
    expect(splitLocalePath(pathname)).toEqual({ locale, path });
  });

  it.each(LOCALIZED_ROUTES)('round-trips %s through English', (route) => {
    expect(splitLocalePath(localePath(route, LOCALE.EN))).toEqual({
      locale: LOCALE.EN,
      path: route,
    });
  });
});
