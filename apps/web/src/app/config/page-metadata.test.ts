import type { Metadata } from 'next';
import { describe, expect, it } from 'vitest';
import { homeMetadata } from '@/screens/home';
import { libraryMetadata } from '@/screens/library';
import {
  atlasDataLicenseMetadata,
  freesurferLicenseMetadata,
  licensesMetadata,
} from '@/screens/licenses';
import { privacyMetadata } from '@/screens/privacy';
import { quizMetadata } from '@/screens/quiz';
import { workbookMetadata } from '@/screens/workbook';
import { LOCALE, LOCALES, localePath, ROUTE } from '@/shared/config';
import type { Locale } from '@/shared/config';
import { rootMetadata } from './root-metadata';

const LOCALIZED_PAGES: ReadonlyArray<readonly [string, Readonly<Record<Locale, Metadata>>]> = [
  [ROUTE.ROOT, homeMetadata],
  [ROUTE.WORKBOOK, workbookMetadata],
  [ROUTE.KIRA, quizMetadata],
  [ROUTE.LIBRARY, libraryMetadata],
  [ROUTE.LICENSES, licensesMetadata],
  [ROUTE.LICENSE_FREESURFER, freesurferLicenseMetadata],
  [ROUTE.LICENSE_ATLAS_DATA, atlasDataLicenseMetadata],
  [ROUTE.PRIVACY, privacyMetadata],
];

const OG_LOCALE: Readonly<Record<Locale, string>> = { [LOCALE.RU]: 'ru_RU', [LOCALE.EN]: 'en_US' };

const PAGES: ReadonlyArray<readonly [string, Locale, Metadata]> = LOCALIZED_PAGES.flatMap(
  ([path, metadata]) => LOCALES.map((locale) => [path, locale, metadata[locale]] as const),
);

const MIN_DESCRIPTION = 70;
const MAX_DESCRIPTION = 130;
const MIN_TITLE = 30;
const MAX_TITLE = 60;

describe('page metadata', () => {
  it.each(PAGES)(
    'describes %s in %s with a canonical URL and a social card',
    (path, locale, metadata) => {
      const description = metadata.description ?? '';
      const url = localePath(path, locale);

      expect(description.length).toBeGreaterThanOrEqual(MIN_DESCRIPTION);
      expect(description.length).toBeLessThanOrEqual(MAX_DESCRIPTION);
      expect(description).not.toMatch(/^meta\./u);
      expect(metadata.alternates?.canonical).toBe(url);
      expect(metadata.alternates?.languages).toEqual({
        ru: path,
        en: localePath(path, LOCALE.EN),
        'x-default': path,
      });
      expect(metadata.openGraph).toMatchObject({
        url,
        description,
        siteName: 'Neuroctivity',
        locale: OG_LOCALE[locale],
        images: [expect.objectContaining({ url: '/atlas-preview.jpg' })],
      });
      expect(metadata.twitter).toMatchObject({ card: 'summary_large_image' });
    },
  );

  it.each(PAGES)('leaves the tab title to the screen on %s in %s', (_path, _locale, metadata) => {
    expect(metadata).not.toHaveProperty('title');
  });

  it.each(PAGES)(
    'gives %s in %s a title search engines show in full',
    (_path, _locale, metadata) => {
      const title = String(metadata.twitter?.title ?? '');

      expect(title.length).toBeGreaterThanOrEqual(MIN_TITLE);
      expect(title.length).toBeLessThanOrEqual(MAX_TITLE);
    },
  );

  it('gives every description its own text', () => {
    const descriptions = PAGES.map(([, , metadata]) => metadata.description);

    expect(new Set(descriptions).size).toBe(descriptions.length);
  });

  it.each(LOCALES)('sets the base URL, the site name and a preview image once in %s', (locale) => {
    expect(rootMetadata[locale].metadataBase).toBeInstanceOf(URL);
    expect(rootMetadata[locale].openGraph).toMatchObject({
      siteName: 'Neuroctivity',
      type: 'website',
      locale: OG_LOCALE[locale],
      url: localePath(ROUTE.ROOT, locale),
    });
    expect(rootMetadata[locale]).not.toHaveProperty('title');
  });
});
