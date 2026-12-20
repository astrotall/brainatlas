const WHITESPACE_RUN = /\s+/u;

export const normalizeText = (text: string): string => text.normalize('NFC').trim();

export const normalizeName = (name: string): string =>
  normalizeText(name).split(WHITESPACE_RUN).filter(Boolean).join(' ');

export const countCodePoints = (text: string): number => [...text].length;
