import { DEFAULT_LOCALE, LOCALE, LOCALES } from './locales';
import type { Locale } from './locales';
import { ROUTE } from './routes';

export const LOCALE_PREFIX: Readonly<Record<Locale, string>> = {
  [LOCALE.RU]: '',
  [LOCALE.EN]: '/en',
};

export const LOCALIZED_ROUTES: readonly string[] = [
  ROUTE.ROOT,
  ROUTE.WORKBOOK,
  ROUTE.KIRA,
  ROUTE.LIBRARY,
  ROUTE.LICENSES,
  ROUTE.LICENSE_FREESURFER,
  ROUTE.LICENSE_ATLAS_DATA,
  ROUTE.PRIVACY,
  ROUTE.PSYCHOLOGIST,
];

const HASH = '#';

export const localePath = (href: string, locale: Locale): string => {
  const hashAt = href.indexOf(HASH);
  const path = hashAt === -1 ? href : href.slice(0, hashAt);
  const hash = hashAt === -1 ? '' : href.slice(hashAt);
  const prefix = LOCALE_PREFIX[locale];
  if (prefix === '' || !LOCALIZED_ROUTES.includes(path)) {
    return href;
  }
  return `${path === ROUTE.ROOT ? prefix : `${prefix}${path}`}${hash}`;
};

export interface LocalizedPathname {
  locale: Locale;
  path: string;
}

export const splitLocalePath = (pathname: string): LocalizedPathname => {
  const match = LOCALES.find((locale) => {
    const prefix = LOCALE_PREFIX[locale];
    return prefix !== '' && (pathname === prefix || pathname.startsWith(`${prefix}/`));
  });
  if (match === undefined) {
    return { locale: DEFAULT_LOCALE, path: pathname };
  }
  const rest = pathname.slice(LOCALE_PREFIX[match].length);
  return { locale: match, path: rest === '' ? ROUTE.ROOT : rest };
};
