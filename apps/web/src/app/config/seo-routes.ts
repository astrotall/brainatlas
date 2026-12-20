import type { MetadataRoute } from 'next';
import {
  API_PREFIX,
  LOCALES,
  localePath,
  LOCALIZED_ROUTES,
  ROUTE,
  SITE_URL,
  SITEMAP_PATH,
} from '@/shared/config';
import { languageAlternates } from '@/shared/lib';

const INDEXED_ROUTES: readonly string[] = [
  ROUTE.ROOT,
  ROUTE.WORKBOOK,
  ROUTE.KIRA,
  ROUTE.LIBRARY,
  ROUTE.ATLAS,
  ROUTE.LICENSES,
  ROUTE.LICENSE_FREESURFER,
  ROUTE.LICENSE_ATLAS_DATA,
  ROUTE.PRIVACY,
  ROUTE.PSYCHOLOGIST,
];

const absolute = (path: string): string => `${SITE_URL}${path}`;

export const robots = (): MetadataRoute.Robots => ({
  rules: { userAgent: '*', allow: ROUTE.ROOT, disallow: `${API_PREFIX}/` },
  sitemap: absolute(SITEMAP_PATH),
});

export const sitemap = (): MetadataRoute.Sitemap =>
  INDEXED_ROUTES.flatMap((path) => {
    if (!LOCALIZED_ROUTES.includes(path)) {
      return [{ url: absolute(path) }];
    }
    const languages = Object.fromEntries(
      Object.entries(languageAlternates(path)).map(([language, href]) => [
        language,
        absolute(href),
      ]),
    );
    return LOCALES.map((locale) => ({
      url: absolute(localePath(path, locale)),
      alternates: { languages },
    }));
  });
