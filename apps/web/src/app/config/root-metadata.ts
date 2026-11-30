import type { Metadata } from 'next';
import { DEFAULT_LOCALE, ROUTE, SITE_NAME, SITE_URL } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { socialMetadata } from '@/shared/lib';

const description = i18n.getFixedT(DEFAULT_LOCALE)('site.description');

export const rootMetadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  applicationName: SITE_NAME,
  description,
  ...socialMetadata({ title: SITE_NAME, description, path: ROUTE.ROOT }),
};
