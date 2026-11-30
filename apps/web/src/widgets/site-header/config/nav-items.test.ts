import { describe, expect, it } from 'vitest';
import { ROUTE } from '@/shared/config';
import { buildNavItems, homeHref, NAV_KEY } from './nav-items';

describe('header navigation', () => {
  it('uses in-page anchors on the home page, except for the library page', () => {
    expect(buildNavItems(true).map(({ href }) => href)).toEqual([
      '#course',
      '#atlas',
      ROUTE.LIBRARY,
      '#reviews',
    ]);
  });

  it('links other pages to the home sections and the atlas page', () => {
    expect(buildNavItems(false)).toEqual([
      { key: NAV_KEY.COURSE, href: `${ROUTE.ROOT}#course` },
      { key: NAV_KEY.ATLAS, href: ROUTE.ATLAS },
      { key: NAV_KEY.LIBRARY, href: ROUTE.LIBRARY },
      { key: NAV_KEY.REVIEWS, href: `${ROUTE.ROOT}#reviews` },
    ]);
  });

  it('sends the logo to the top of the home page or to the root', () => {
    expect(homeHref(true)).toBe('#top');
    expect(homeHref(false)).toBe(ROUTE.ROOT);
  });
});
