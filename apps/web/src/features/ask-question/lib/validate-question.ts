import { countCodePoints, normalizeName, normalizeText } from '@/shared/lib';
import {
  QUESTION_NAME_MAX_LENGTH,
  QUESTION_TEXT_MAX_LENGTH,
  QUESTION_TEXT_MIN_LENGTH,
} from '../config/question-limits';

export const QUESTION_ERROR = {
  TEXT_TOO_SHORT: 'textTooShort',
  TEXT_TOO_LONG: 'textTooLong',
  NAME_TOO_LONG: 'nameTooLong',
  TURNSTILE_PENDING: 'turnstilePending',
} as const;

export type QuestionError = (typeof QUESTION_ERROR)[keyof typeof QUESTION_ERROR];

export interface QuestionInput {
  text: string;
  name: string;
}

export const validateQuestion = ({ text, name }: QuestionInput): QuestionError | null => {
  const length = countCodePoints(normalizeText(text));
  if (length < QUESTION_TEXT_MIN_LENGTH) {
    return QUESTION_ERROR.TEXT_TOO_SHORT;
  }
  if (length > QUESTION_TEXT_MAX_LENGTH) {
    return QUESTION_ERROR.TEXT_TOO_LONG;
  }
  return countCodePoints(normalizeName(name)) > QUESTION_NAME_MAX_LENGTH
    ? QUESTION_ERROR.NAME_TOO_LONG
    : null;
};

export const toOptionalName = (name: string): string | null => {
  const normalized = normalizeName(name);
  return normalized === '' ? null : normalized;
};
