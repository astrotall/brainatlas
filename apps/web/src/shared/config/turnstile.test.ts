import { describe, expect, it } from 'vitest';
import { resolveTurnstileSiteKey, TURNSTILE_TEST_SITE_KEY } from './turnstile';

const REAL_KEY = '0x4AAAAAAABkMYinukE8nzY';

describe('resolveTurnstileSiteKey', () => {
  it('uses the configured key', () => {
    expect(resolveTurnstileSiteKey({ value: REAL_KEY, isProduction: true })).toBe(REAL_KEY);
    expect(resolveTurnstileSiteKey({ value: ` ${REAL_KEY} `, isProduction: true })).toBe(REAL_KEY);
  });

  it.each([undefined, '', '   '])(
    'falls back to the test key outside production for %j',
    (value) => {
      expect(resolveTurnstileSiteKey({ value, isProduction: false })).toBe(TURNSTILE_TEST_SITE_KEY);
    },
  );

  it.each([undefined, '', '   '])('closes the form in production without a key (%j)', (value) => {
    expect(resolveTurnstileSiteKey({ value, isProduction: true })).toBeNull();
  });

  it.each(['1x00000000000000000000AA', '2x00000000000000000000AB', '3x00000000000000000000FF'])(
    'never ships the Cloudflare test key %s to production',
    (value) => {
      expect(resolveTurnstileSiteKey({ value, isProduction: true })).toBeNull();
      expect(resolveTurnstileSiteKey({ value, isProduction: false })).toBe(value);
    },
  );
});
