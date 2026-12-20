import { describe, expect, it } from 'vitest';
import {
  QUESTION_CONTACT_MAX_LENGTH,
  QUESTION_NAME_MAX_LENGTH,
  QUESTION_TEXT_MAX_LENGTH,
  QUESTION_TEXT_MIN_LENGTH,
} from '../config/question-limits';
import { QUESTION_ERROR, toOptionalName, validateQuestion } from './validate-question';

const TEXT = 'а'.repeat(QUESTION_TEXT_MIN_LENGTH);
const DOMAIN = '@mail.ru';
const LONGEST_EMAIL = `${'a'.repeat(64)}@${'b'.repeat(63)}.${'c'.repeat(63)}.${'d'.repeat(58)}.ru`;

describe('validateQuestion', () => {
  it('builds the longest email at the contact limit', () => {
    expect(LONGEST_EMAIL).toHaveLength(QUESTION_CONTACT_MAX_LENGTH);
  });

  it.each([
    ['the shortest text and no name', { text: TEXT, name: '' }],
    ['a blank name', { text: TEXT, name: '   ' }],
    ['the longest text', { text: 'а'.repeat(QUESTION_TEXT_MAX_LENGTH), name: '' }],
    ['the longest name', { text: TEXT, name: 'я'.repeat(QUESTION_NAME_MAX_LENGTH) }],
    ['emoji counted as one each', { text: '🧠'.repeat(QUESTION_TEXT_MIN_LENGTH), name: '' }],
    ['a blank contact', { text: TEXT, name: '', contact: ' \n ' }],
    ['the shortest Telegram handle', { text: TEXT, name: '', contact: '@anna_' }],
    ['the longest Telegram handle', { text: TEXT, name: '', contact: `@${'a'.repeat(32)}` }],
    ['a trimmed email', { text: TEXT, name: '', contact: '  anna.k+psy@mail.ru ' }],
    [
      'the longest email',
      {
        text: TEXT,
        name: '',
        contact: LONGEST_EMAIL,
      },
    ],
  ])('accepts %s', (_case, input) => {
    expect(validateQuestion({ contact: '', ...input })).toBeNull();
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
    [
      'a contact one too long',
      {
        text: TEXT,
        name: '',
        contact: `${'a'.repeat(QUESTION_CONTACT_MAX_LENGTH - DOMAIN.length + 1)}${DOMAIN}`,
      },
      QUESTION_ERROR.CONTACT_TOO_LONG,
    ],
    [
      'a handle one short',
      { text: TEXT, name: '', contact: '@anna' },
      QUESTION_ERROR.CONTACT_INVALID,
    ],
    [
      'a handle one too long',
      { text: TEXT, name: '', contact: `@${'a'.repeat(33)}` },
      QUESTION_ERROR.CONTACT_INVALID,
    ],
    [
      'a handle without @',
      { text: TEXT, name: '', contact: 'anna_k' },
      QUESTION_ERROR.CONTACT_INVALID,
    ],
    [
      'a phone number',
      { text: TEXT, name: '', contact: '+7 999 123-45-67' },
      QUESTION_ERROR.CONTACT_INVALID,
    ],
    [
      'a t.me link',
      { text: TEXT, name: '', contact: 't.me/anna_k' },
      QUESTION_ERROR.CONTACT_INVALID,
    ],
    ['a doubled @', { text: TEXT, name: '', contact: 'a@@b.ru' }, QUESTION_ERROR.CONTACT_INVALID],
    [
      'a Cyrillic domain',
      { text: TEXT, name: '', contact: 'a@почта.рф' },
      QUESTION_ERROR.CONTACT_INVALID,
    ],
  ])('rejects %s', (_case, input, error) => {
    expect(validateQuestion({ contact: '', ...input })).toBe(error);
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
