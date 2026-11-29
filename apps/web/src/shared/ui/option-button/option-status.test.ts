import { describe, expect, it } from 'vitest';
import { OPTION_STATUS, optionStatus } from './option-status';

describe('optionStatus', () => {
  it('keeps every option idle before a choice', () => {
    expect(optionStatus('a', null, 'a')).toBe(OPTION_STATUS.IDLE);
    expect(optionStatus('b', null, 'a')).toBe(OPTION_STATUS.IDLE);
  });

  it('marks the correct option even when another was chosen', () => {
    expect(optionStatus('a', 'b', 'a')).toBe(OPTION_STATUS.CORRECT);
  });

  it('marks only the wrong choice as incorrect', () => {
    expect(optionStatus('b', 'b', 'a')).toBe(OPTION_STATUS.INCORRECT);
    expect(optionStatus('c', 'b', 'a')).toBe(OPTION_STATUS.IDLE);
  });
});
