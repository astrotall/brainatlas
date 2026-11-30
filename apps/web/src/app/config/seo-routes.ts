import type { MetadataRoute } from 'next';
import { API_PREFIX, ROUTE, SITE_URL, SITEMAP_PATH } from '@/shared/config';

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
];

export const robots = (): MetadataRoute.Robots => ({
  rules: { userAgent: '*', allow: ROUTE.ROOT, disallow: `${API_PREFIX}/` },
  sitemap: `${SITE_URL}${SITEMAP_PATH}`,
});

export const sitemap = (): MetadataRoute.Sitemap =>
  INDEXED_ROUTES.map((path) => ({ url: `${SITE_URL}${path}` }));
