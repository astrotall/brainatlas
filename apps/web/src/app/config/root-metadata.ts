import type { Metadata } from 'next';
import { ROUTE, SITE_NAME, SITE_URL } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { byLocale, socialMetadata } from '@/shared/lib';

export const rootMetadata = byLocale((locale): Metadata => {
  const description = i18n.getFixedT(locale)('site.description');
  return {
    metadataBase: new URL(SITE_URL),
    applicationName: SITE_NAME,
    description,
    ...socialMetadata({ title: SITE_NAME, description, path: ROUTE.ROOT, locale }),
  };
});
