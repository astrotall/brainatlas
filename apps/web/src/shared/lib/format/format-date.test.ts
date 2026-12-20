import { describe, expect, it } from 'vitest';
import { formatDate, formatDayMonth } from './format-date';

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

describe('formatDayMonth', () => {
  it.each([
    ['ru', '25 декабря'],
    ['en', 'December 25'],
  ])('formats a date without the year for %s', (locale, expected) => {
    expect(formatDayMonth('2026-12-25', locale)).toBe(expected);
  });

  it('returns an empty string for a date that does not parse', () => {
    expect(formatDayMonth('not a date', 'ru')).toBe('');
  });
});
