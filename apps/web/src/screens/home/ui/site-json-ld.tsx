'use client';

import '../config/home-translations';
import type { ReactNode } from 'react';
import { LOCALES, localePath, ROUTE, SITE_NAME, SITE_URL, SOCIAL_LINK } from '@/shared/config';
import type { Locale } from '@/shared/config';
import { i18nFor, useLocale } from '@/shared/i18n';
import { TEAM } from '../config/team';

const SCRIPT_END = /</gu;
const ESCAPED_LESS_THAN = '\\u003c';

const siteData = (locale: Locale): object => {
  const t = i18nFor(locale).t;
  const url = `${SITE_URL}${localePath(ROUTE.ROOT, locale)}`;
  return {
    '@context': 'https://schema.org',
    '@type': 'WebSite',
    name: SITE_NAME,
    url,
    description: t('common:site.description'),
    inLanguage: locale,
    availableLanguage: [...LOCALES],
    isAccessibleForFree: true,
    publisher: {
      '@type': 'Organization',
      name: SITE_NAME,
      url,
      sameAs: [SOCIAL_LINK.TELEGRAM],
      founder: TEAM.map((member) => ({
        '@type': 'Person',
        name: t(`home:team.members.${member.id}`),
      })),
    },
  };
};

export const SiteJsonLd = (): ReactNode => (
  <script
    type="application/ld+json"
    dangerouslySetInnerHTML={{
      __html: JSON.stringify(siteData(useLocale())).replace(SCRIPT_END, ESCAPED_LESS_THAN),
    }}
  />
);
