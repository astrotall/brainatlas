import { describe, expect, it } from 'vitest';
import { shuffle } from './shuffle';

const sequence = (values: readonly number[]): (() => number) => {
  let index = 0;
  return () => {
    const value = values[index % values.length] ?? 0;
    index += 1;
    return value;
  };
};

describe('shuffle', () => {
  it('keeps every value exactly once', () => {
    const values = [1, 2, 3, 4, 5];

    expect(shuffle(values, Math.random).toSorted()).toEqual(values);
  });

  it('does not mutate the input', () => {
    const values = ['a', 'b', 'c'];

    shuffle(values, () => 0);

    expect(values).toEqual(['a', 'b', 'c']);
  });

  it('keeps the order when every draw picks the last slot', () => {
    expect(shuffle(['a', 'b', 'c'], () => 0.999)).toEqual(['a', 'b', 'c']);
  });

  it('swaps the last value into the drawn slot', () => {
    expect(shuffle(['a', 'b', 'c'], sequence([0, 0.999]))).toEqual(['c', 'b', 'a']);
  });

  it('returns an empty list for an empty input', () => {
    expect(shuffle([], () => 0)).toEqual([]);
  });
});
