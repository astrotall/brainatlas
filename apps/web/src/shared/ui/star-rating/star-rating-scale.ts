export const STAR_RATING_MAX = 5;

export const STAR_VALUES: readonly number[] = Array.from(
  { length: STAR_RATING_MAX },
  (_, index) => index + 1,
);
