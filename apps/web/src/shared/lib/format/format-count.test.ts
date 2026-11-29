import { describe, expect, it } from 'vitest';
import { formatCount } from './format-count';

describe('formatCount', () => {
  it.each([
    ['en', 0, '0'],
    ['en', 1234567, '1,234,567'],
    ['ru', 1234567, new Intl.NumberFormat('ru').format(1234567)],
  ])('formats %s %i as %s', (locale, value, expected) => {
    expect(formatCount(value, locale)).toBe(expected);
  });

  it('groups thousands in Russian with a space, not a comma', () => {
    expect(formatCount(12345, 'ru')).toMatch(/^12\s345$/u);
  });
});
