import { PUBLIC_FILE, toPublicPath } from './public-files';

export const ROUTE = {
  ROOT: '/',
  WORKBOOK: '/workbook',
  KIRA: '/kira',
  ATLAS: '/atlas',
  LICENSES: '/licenses',
  LIBRARY: '/library',
  LICENSE_FREESURFER: '/licenses/freesurfer',
  LICENSE_ATLAS_DATA: '/licenses/atlas-data',
  PRIVACY: '/privacy',
  PSYCHOLOGIST: '/psychologist',
} as const;

const ATLAS_EMBED_QUERY = 'embed=1&mode=p:memory&v=12';

export const ATLAS_EMBED_URL = `${ROUTE.ATLAS}?${ATLAS_EMBED_QUERY}`;

export const atlasModePath = (mode: string): string => `${ROUTE.ATLAS}?mode=${mode}`;

export interface Rewrite {
  readonly source: string;
  readonly destination: string;
}

export type LegacyRewrite = Rewrite;

export const LEGACY_REWRITES: readonly LegacyRewrite[] = [
  { source: ROUTE.ATLAS, destination: toPublicPath(PUBLIC_FILE.ATLAS) },
];

export interface Redirect {
  readonly source: string;
  readonly destination: string;
  readonly permanent: boolean;
}

export const RETIRED_PAGE_PATH = {
  HOME: '/index',
  HOME_HTML: '/index.html',
  WORKBOOK_HTML: '/workbook.html',
  KIRA_HTML: '/kira.html',
  ATLAS: '/mozg-3d-atlas-2',
  ATLAS_HTML: '/mozg-3d-atlas-2.html',
} as const;

export const LEGACY_REDIRECTS: readonly Redirect[] = [
  { source: RETIRED_PAGE_PATH.HOME, destination: ROUTE.ROOT, permanent: true },
  { source: RETIRED_PAGE_PATH.HOME_HTML, destination: ROUTE.ROOT, permanent: true },
  { source: RETIRED_PAGE_PATH.WORKBOOK_HTML, destination: ROUTE.WORKBOOK, permanent: true },
  { source: RETIRED_PAGE_PATH.KIRA_HTML, destination: ROUTE.KIRA, permanent: true },
  { source: RETIRED_PAGE_PATH.ATLAS, destination: ROUTE.ATLAS, permanent: true },
  { source: RETIRED_PAGE_PATH.ATLAS_HTML, destination: ROUTE.ATLAS, permanent: true },
];

export const API_PREFIX = '/api';

export const API_PATH = {
  REVIEWS: `${API_PREFIX}/reviews`,
  STATS: `${API_PREFIX}/stats`,
  VISIT: `${API_PREFIX}/visit`,
  QUESTIONS: `${API_PREFIX}/questions`,
  QUESTION_STATS: `${API_PREFIX}/questions/stats`,
} as const;

export const LOCAL_API_ORIGIN = 'http://127.0.0.1:8000';

const API_ANY_PATH = `${API_PREFIX}/:path*`;

export const LOCAL_API_REWRITES: readonly Rewrite[] = [
  { source: API_ANY_PATH, destination: `${LOCAL_API_ORIGIN}${API_ANY_PATH}` },
];

export interface RewriteOptions {
  readonly isLocalDevelopment: boolean;
}

export const buildRewrites = ({ isLocalDevelopment }: RewriteOptions): Rewrite[] => [
  ...LEGACY_REWRITES,
  ...(isLocalDevelopment ? LOCAL_API_REWRITES : []),
];
