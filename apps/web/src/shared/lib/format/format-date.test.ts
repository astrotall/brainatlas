import { describe, expect, it } from 'vitest';
import { formatDate } from './format-date';

describe('formatDate', () => {
  it.each([
    ['ru', '5 марта 2026 г.'],
    ['en', 'March 5, 2026'],
  ])('formats an ISO timestamp for %s', (locale, expected) => {
    expect(formatDate('2026-03-05T12:00:00Z', locale)).toBe(expected);
  });

  it.each(['', 'not a date', '2026-13-45'])('returns an empty string for %j', (value) => {
    expect(formatDate(value, 'ru')).toBe('');
  });
});
