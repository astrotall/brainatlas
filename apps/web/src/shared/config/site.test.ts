import { describe, expect, it } from 'vitest';
import { resolveSiteUrl } from './site';

describe('resolveSiteUrl', () => {
  it('prefers an explicit SITE_URL and drops a trailing slash', () => {
    expect(
      resolveSiteUrl({
        explicit: 'https://neuroctivity.ru/',
        vercelProductionHost: 'x.vercel.app',
      }),
    ).toBe('https://neuroctivity.ru');
  });

  it('falls back to the Vercel production host over https', () => {
    expect(
      resolveSiteUrl({ explicit: undefined, vercelProductionHost: 'brainatlas-ebon.vercel.app' }),
    ).toBe('https://brainatlas-ebon.vercel.app');
  });

  it.each([
    ['nothing set', undefined, undefined],
    ['blank values', '  ', '  '],
    ['a value that is not a URL', 'neuroctivity', undefined],
    ['a non-web scheme', 'javascript:alert(1)', undefined],
  ])('uses the local address for %s', (_case, explicit, vercelProductionHost) => {
    expect(resolveSiteUrl({ explicit, vercelProductionHost })).toBe('http://localhost:3000');
  });
});
