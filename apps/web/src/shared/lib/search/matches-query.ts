const WHITESPACE = /\s+/u;
const RUSSIAN_ENDING = /(?<=\p{Script=Cyrillic}{4})[аеёийоуыьэюя]$/u;

export const toStem = (word: string): string => word.replace(RUSSIAN_ENDING, '');

export const splitQuery = (query: string): string[] =>
  query.toLocaleLowerCase().split(WHITESPACE).filter(Boolean);

export const matchesQuery = (lowerCaseText: string, query: string): boolean =>
  query
    .toLocaleLowerCase()
    .split(WHITESPACE)
    .every((word) => lowerCaseText.includes(toStem(word)));
