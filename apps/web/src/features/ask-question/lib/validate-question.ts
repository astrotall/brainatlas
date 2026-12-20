import { countCodePoints, normalizeName, normalizeText } from '@/shared/lib';
import {
  QUESTION_CONTACT_MAX_LENGTH,
  QUESTION_NAME_MAX_LENGTH,
  QUESTION_TEXT_MAX_LENGTH,
  QUESTION_TEXT_MIN_LENGTH,
} from '../config/question-limits';

export const QUESTION_ERROR = {
  TEXT_TOO_SHORT: 'textTooShort',
  TEXT_TOO_LONG: 'textTooLong',
  NAME_TOO_LONG: 'nameTooLong',
  CONTACT_TOO_LONG: 'contactTooLong',
  CONTACT_INVALID: 'contactInvalid',
  TURNSTILE_PENDING: 'turnstilePending',
} as const;

export type QuestionError = (typeof QUESTION_ERROR)[keyof typeof QUESTION_ERROR];

export interface QuestionInput {
  text: string;
  name: string;
  contact: string;
}

const TELEGRAM_HANDLE = /^@[A-Za-z0-9_]{5,32}$/;
const EMAIL_ADDRESS =
  /^(?=[^@]{1,64}@)[A-Za-z0-9_%+-]+(?:\.[A-Za-z0-9_%+-]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$/;

const textError = (text: string): QuestionError | null => {
  const length = countCodePoints(normalizeText(text));
  if (length < QUESTION_TEXT_MIN_LENGTH) {
    return QUESTION_ERROR.TEXT_TOO_SHORT;
  }
  return length > QUESTION_TEXT_MAX_LENGTH ? QUESTION_ERROR.TEXT_TOO_LONG : null;
};

const nameError = (name: string): QuestionError | null =>
  countCodePoints(normalizeName(name)) > QUESTION_NAME_MAX_LENGTH
    ? QUESTION_ERROR.NAME_TOO_LONG
    : null;

const contactError = (contact: string): QuestionError | null => {
  const normalized = normalizeName(contact);
  if (normalized === '') {
    return null;
  }
  if (countCodePoints(normalized) > QUESTION_CONTACT_MAX_LENGTH) {
    return QUESTION_ERROR.CONTACT_TOO_LONG;
  }
  return TELEGRAM_HANDLE.test(normalized) || EMAIL_ADDRESS.test(normalized)
    ? null
    : QUESTION_ERROR.CONTACT_INVALID;
};

export const validateQuestion = ({ text, name, contact }: QuestionInput): QuestionError | null =>
  textError(text) ?? nameError(name) ?? contactError(contact);

export const toOptionalName = (name: string): string | null => {
  const normalized = normalizeName(name);
  return normalized === '' ? null : normalized;
};
