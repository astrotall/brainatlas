import { describe, expect, it } from 'vitest';
import { classNames } from './class-names';

describe('classNames', () => {
  it('joins the truthy parts with single spaces', () => {
    expect(classNames('a', false, 'b', null, undefined, '', 'c')).toBe('a b c');
  });

  it('returns an empty string when nothing is set', () => {
    expect(classNames(false, null, undefined)).toBe('');
  });
});
