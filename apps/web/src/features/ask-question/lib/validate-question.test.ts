import { describe, expect, it } from 'vitest';
import {
  QUESTION_NAME_MAX_LENGTH,
  QUESTION_TEXT_MAX_LENGTH,
  QUESTION_TEXT_MIN_LENGTH,
} from '../config/question-limits';
import { QUESTION_ERROR, toOptionalName, validateQuestion } from './validate-question';

const TEXT = 'а'.repeat(QUESTION_TEXT_MIN_LENGTH);

describe('validateQuestion', () => {
  it.each([
    ['the shortest text and no name', { text: TEXT, name: '' }],
    ['a blank name', { text: TEXT, name: '   ' }],
    ['the longest text', { text: 'а'.repeat(QUESTION_TEXT_MAX_LENGTH), name: '' }],
    ['the longest name', { text: TEXT, name: 'я'.repeat(QUESTION_NAME_MAX_LENGTH) }],
    ['emoji counted as one each', { text: '🧠'.repeat(QUESTION_TEXT_MIN_LENGTH), name: '' }],
  ])('accepts %s', (_case, input) => {
    expect(validateQuestion(input)).toBeNull();
  });

  it.each([
    ['a text one short', { text: TEXT.slice(1), name: '' }, QUESTION_ERROR.TEXT_TOO_SHORT],
    [
      'a text that is only spaces',
      { text: ' '.repeat(20), name: '' },
      QUESTION_ERROR.TEXT_TOO_SHORT,
    ],
    [
      'a text one too long',
      { text: 'а'.repeat(QUESTION_TEXT_MAX_LENGTH + 1), name: '' },
      QUESTION_ERROR.TEXT_TOO_LONG,
    ],
    [
      'a name one too long',
      { text: TEXT, name: 'я'.repeat(QUESTION_NAME_MAX_LENGTH + 1) },
      QUESTION_ERROR.NAME_TOO_LONG,
    ],
  ])('rejects %s', (_case, input, error) => {
    expect(validateQuestion(input)).toBe(error);
  });
});

describe('toOptionalName', () => {
  it.each([
    ['', null],
    ['  \n ', null],
    ['  Анна   Мария ', 'Анна Мария'],
    ['@anna_k', '@anna_k'],
  ])('turns %j into %j', (name, expected) => {
    expect(toOptionalName(name)).toBe(expected);
  });
});
