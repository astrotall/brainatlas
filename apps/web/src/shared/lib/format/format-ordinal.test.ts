import { describe, expect, it } from 'vitest';
import { formatOrdinal } from './format-ordinal';

describe('formatOrdinal', () => {
  it.each([
    [0, '01'],
    [8, '09'],
    [9, '10'],
    [99, '100'],
  ])('numbers index %i as %s', (index, expected) => {
    expect(formatOrdinal(index)).toBe(expected);
  });
});
