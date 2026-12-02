const WHITESPACE = /\s+/u;
const RUSSIAN_ENDING = /(?<=\p{Script=Cyrillic}{4})[аеёийоуыьэюя]$/u;

const toStem = (word: string): string => word.replace(RUSSIAN_ENDING, '');

export const matchesQuery = (lowerCaseText: string, query: string): boolean =>
  query
    .toLocaleLowerCase()
    .split(WHITESPACE)
    .every((word) => lowerCaseText.includes(toStem(word)));
