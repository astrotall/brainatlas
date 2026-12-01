import { z } from 'zod';

const LOCAL_SITE_URL = 'http://localhost:3000';
const HTTPS = 'https://';

const urlSchema = z.url({ protocol: /^https?$/u });

export interface SiteUrlEnvironment {
  explicit: string | undefined;
  vercelProductionHost: string | undefined;
}

const parse = (value: string | undefined): string | null => {
  const trimmed = value?.trim().replace(/\/+$/u, '') ?? '';
  const result = urlSchema.safeParse(trimmed);
  return result.success ? result.data : null;
};

export const resolveSiteUrl = ({ explicit, vercelProductionHost }: SiteUrlEnvironment): string => {
  const host = vercelProductionHost?.trim() ?? '';
  return parse(explicit) ?? (host === '' ? null : parse(`${HTTPS}${host}`)) ?? LOCAL_SITE_URL;
};

export const SITE_URL = resolveSiteUrl({
  explicit: process.env.SITE_URL,
  vercelProductionHost: process.env.VERCEL_PROJECT_PRODUCTION_URL,
});

export const SITE_NAME = 'Neuroctivity';

export const SITEMAP_PATH = '/sitemap.xml';

export const SOCIAL_LINK = {
  TELEGRAM: 'https://t.me/weareconnectedd',
  STUDIO_TELEGRAM: 'https://t.me/cerkoveztech',
} as const;

export const MADE_BY = 'Cerkovez Tech';
