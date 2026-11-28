export const LOCALE = {
  RU: 'ru',
  EN: 'en',
} as const;

export type Locale = (typeof LOCALE)[keyof typeof LOCALE];

export const LOCALES: readonly [Locale, ...Locale[]] = [LOCALE.RU, LOCALE.EN];

export const DEFAULT_LOCALE: Locale = LOCALE.RU;

export const isLocale = (value: string): value is Locale =>
  LOCALES.some((locale) => locale === value);

export const toLocale = (value: string): Locale => (isLocale(value) ? value : DEFAULT_LOCALE);
