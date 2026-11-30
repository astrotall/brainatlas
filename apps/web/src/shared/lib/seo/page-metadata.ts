import type { Metadata } from 'next';
import { ATLAS_PREVIEW_SIZE, PUBLIC_FILE, SITE_NAME, toPublicPath } from '@/shared/config';

const OG_LOCALE = 'ru_RU';
const OG_ALTERNATE_LOCALE = 'en_US';
const PREVIEW_URL = toPublicPath(PUBLIC_FILE.ATLAS_PREVIEW);

export interface PageMetadataInput {
  title: string;
  description: string;
  path: string;
}

export const socialMetadata = ({
  title,
  description,
  path,
}: PageMetadataInput): Pick<Metadata, 'openGraph' | 'twitter'> => ({
  openGraph: {
    type: 'website',
    siteName: SITE_NAME,
    locale: OG_LOCALE,
    alternateLocale: [OG_ALTERNATE_LOCALE],
    title,
    description,
    url: path,
    images: [{ url: PREVIEW_URL, ...ATLAS_PREVIEW_SIZE, alt: title }],
  },
  twitter: {
    card: 'summary_large_image',
    title,
    description,
    images: [PREVIEW_URL],
  },
});

export const pageMetadata = (input: PageMetadataInput): Metadata => ({
  description: input.description,
  alternates: { canonical: input.path },
  ...socialMetadata(input),
});
