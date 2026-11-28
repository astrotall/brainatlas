import { describe, expect, it } from 'vitest';
import { DEFAULT_LOCALE, isLocale, LOCALE, toLocale } from './locales';

describe('locale guards', () => {
  it.each([LOCALE.RU, LOCALE.EN])('accepts %s', (value) => {
    expect(isLocale(value)).toBe(true);
    expect(toLocale(value)).toBe(value);
  });

  it.each(['', 'EN', 'en-GB', 'de', ' ru'])('falls back to the default for %j', (value) => {
    expect(isLocale(value)).toBe(false);
    expect(toLocale(value)).toBe(DEFAULT_LOCALE);
  });
});
