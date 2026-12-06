import { matchesQuery, splitQuery, toStem } from './matches-query';

const WORD = /[\p{L}\p{N}]+/gu;
const MIN_WORD_LENGTH = 4;

const differsAtOnePlace = (a: string, b: string): boolean => {
  const at = [...a].findIndex((letter, index) => letter !== b[index]);
  if (at === -1) {
    return true;
  }
  const isSwap = a[at] === b[at + 1] && a[at + 1] === b[at];
  return a.slice(at + (isSwap ? 2 : 1)) === b.slice(at + (isSwap ? 2 : 1));
};

const dropsOneLetter = (longer: string, shorter: string): boolean => {
  const at = [...shorter].findIndex((letter, index) => letter !== longer[index]);
  return at === -1 || longer.slice(at + 1) === shorter.slice(at);
};

const isOneEditAway = (a: string, b: string): boolean => {
  if (a.length === b.length) {
    return differsAtOnePlace(a, b);
  }
  if (Math.abs(a.length - b.length) > 1) {
    return false;
  }
  return a.length > b.length ? dropsOneLetter(a, b) : dropsOneLetter(b, a);
};

const vocabularyOf = (texts: readonly string[]): string[] => [
  ...new Set(
    texts
      .flatMap((text) => text.match(WORD) ?? [])
      .filter((word) => word.length >= MIN_WORD_LENGTH),
  ),
];

const closestWord = (word: string, vocabulary: readonly string[]): string | null => {
  const stem = toStem(word);
  return (
    vocabulary.find(
      (candidate) => isOneEditAway(word, candidate) || isOneEditAway(stem, toStem(candidate)),
    ) ?? null
  );
};

export const suggestQuery = (query: string, texts: readonly string[]): string | null => {
  const words = splitQuery(query);
  if (words.length === 0 || texts.some((text) => matchesQuery(text, query))) {
    return null;
  }
  const vocabulary = vocabularyOf(texts);
  const corrected = words.map((word) =>
    word.length < MIN_WORD_LENGTH || texts.some((text) => matchesQuery(text, word))
      ? word
      : (closestWord(word, vocabulary) ?? word),
  );
  const suggestion = corrected.join(' ');
  return suggestion !== words.join(' ') && texts.some((text) => matchesQuery(text, suggestion))
    ? suggestion
    : null;
};
