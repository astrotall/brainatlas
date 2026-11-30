import type { ReactNode } from 'react';
import { DEFAULT_LOCALE, LOCALES, SITE_NAME, SITE_URL, SOCIAL_LINK } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import '../config/home-translations';
import { TEAM } from '../config/team';

const SCRIPT_END = /</gu;
const ESCAPED_LESS_THAN = '\\u003c';

const SITE_DATA = {
  '@context': 'https://schema.org',
  '@type': 'WebSite',
  name: SITE_NAME,
  url: `${SITE_URL}/`,
  description: i18n.getFixedT(DEFAULT_LOCALE)('site.description'),
  inLanguage: [...LOCALES],
  isAccessibleForFree: true,
  publisher: {
    '@type': 'Organization',
    name: SITE_NAME,
    url: `${SITE_URL}/`,
    sameAs: [SOCIAL_LINK.TELEGRAM],
    founder: TEAM.map((member) => ({
      '@type': 'Person',
      name: i18n.getFixedT(DEFAULT_LOCALE, 'home')(`team.members.${member.id}`),
    })),
  },
} as const;

export const SiteJsonLd = (): ReactNode => (
  <script
    type="application/ld+json"
    dangerouslySetInnerHTML={{
      __html: JSON.stringify(SITE_DATA).replace(SCRIPT_END, ESCAPED_LESS_THAN),
    }}
  />
);
