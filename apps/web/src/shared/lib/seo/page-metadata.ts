import type { Metadata } from 'next';
import {
  ATLAS_PREVIEW_SIZE,
  DEFAULT_LOCALE,
  LOCALE,
  LOCALES,
  localePath,
  PUBLIC_FILE,
  SITE_NAME,
  toPublicPath,
} from '@/shared/config';
import type { Locale } from '@/shared/config';

const OG_LOCALE: Readonly<Record<Locale, string>> = {
  [LOCALE.RU]: 'ru_RU',
  [LOCALE.EN]: 'en_US',
};
const X_DEFAULT = 'x-default';
const PREVIEW_URL = toPublicPath(PUBLIC_FILE.ATLAS_PREVIEW);

export interface PageMetadataInput {
  title: string;
  description: string;
  path: string;
  locale: Locale;
}

export const byLocale = <Value>(
  build: (locale: Locale) => Value,
): Readonly<Record<Locale, Value>> => ({
  [LOCALE.RU]: build(LOCALE.RU),
  [LOCALE.EN]: build(LOCALE.EN),
});

export const socialMetadata = ({
  title,
  description,
  path,
  locale,
}: PageMetadataInput): Pick<Metadata, 'openGraph' | 'twitter'> => ({
  openGraph: {
    type: 'website',
    siteName: SITE_NAME,
    locale: OG_LOCALE[locale],
    alternateLocale: LOCALES.filter((other) => other !== locale).map((other) => OG_LOCALE[other]),
    title,
    description,
    url: localePath(path, locale),
    images: [{ url: PREVIEW_URL, ...ATLAS_PREVIEW_SIZE, alt: title }],
  },
  twitter: {
    card: 'summary_large_image',
    title,
    description,
    images: [PREVIEW_URL],
  },
});

export const languageAlternates = (path: string): Record<string, string> => ({
  ...Object.fromEntries(LOCALES.map((locale) => [locale, localePath(path, locale)])),
  [X_DEFAULT]: localePath(path, DEFAULT_LOCALE),
});

export const pageMetadata = (input: PageMetadataInput): Metadata => ({
  description: input.description,
  alternates: {
    canonical: localePath(input.path, input.locale),
    languages: languageAlternates(input.path),
  },
  ...socialMetadata(input),
});
