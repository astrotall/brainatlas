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
import { ROUTE } from '@/shared/config';
import { rootMetadata } from './root-metadata';

const PAGES: ReadonlyArray<readonly [string, Metadata]> = [
  [ROUTE.ROOT, homeMetadata],
  [ROUTE.WORKBOOK, workbookMetadata],
  [ROUTE.KIRA, quizMetadata],
  [ROUTE.LIBRARY, libraryMetadata],
  [ROUTE.LICENSES, licensesMetadata],
  [ROUTE.LICENSE_FREESURFER, freesurferLicenseMetadata],
  [ROUTE.LICENSE_ATLAS_DATA, atlasDataLicenseMetadata],
  [ROUTE.PRIVACY, privacyMetadata],
];

const MIN_DESCRIPTION = 70;
const MAX_DESCRIPTION = 130;
const MIN_TITLE = 30;
const MAX_TITLE = 60;

describe('page metadata', () => {
  it.each(PAGES)('describes %s with a canonical URL and a social card', (path, metadata) => {
    const description = metadata.description ?? '';

    expect(description.length).toBeGreaterThanOrEqual(MIN_DESCRIPTION);
    expect(description.length).toBeLessThanOrEqual(MAX_DESCRIPTION);
    expect(description).not.toMatch(/^meta\./u);
    expect(metadata.alternates?.canonical).toBe(path);
    expect(metadata.openGraph).toMatchObject({
      url: path,
      description,
      siteName: 'Neuroctivity',
      locale: 'ru_RU',
      images: [expect.objectContaining({ url: '/atlas-preview.jpg' })],
    });
    expect(metadata.twitter).toMatchObject({ card: 'summary_large_image' });
  });

  it.each(PAGES)('leaves the tab title to the screen on %s', (_path, metadata) => {
    expect(metadata).not.toHaveProperty('title');
  });

  it.each(PAGES)('gives %s a title search engines show in full', (_path, metadata) => {
    const title = String(metadata.twitter?.title ?? '');

    expect(title.length).toBeGreaterThanOrEqual(MIN_TITLE);
    expect(title.length).toBeLessThanOrEqual(MAX_TITLE);
  });

  it('gives every description its own text', () => {
    const descriptions = PAGES.map(([, metadata]) => metadata.description);

    expect(new Set(descriptions).size).toBe(descriptions.length);
  });

  it('sets the base URL, the site name and a preview image once for every page', () => {
    expect(rootMetadata.metadataBase).toBeInstanceOf(URL);
    expect(rootMetadata.openGraph).toMatchObject({ siteName: 'Neuroctivity', type: 'website' });
    expect(rootMetadata).not.toHaveProperty('title');
  });
});
