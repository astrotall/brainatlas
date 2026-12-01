'use client';

import type { ReactNode } from 'react';
import { Trans, useTranslation } from 'react-i18next';
import { useVisitStats } from '@/entities/visit';
import {
  localePath,
  MADE_BY,
  ROUTE,
  SECTION_ID,
  SOCIAL_LINK,
  toSectionAnchor,
} from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { formatCount } from '@/shared/lib';
import { TEXT_LINK_UNDERLINE, TextLink } from '@/shared/ui';

const FOOTER_LINKS = [
  { key: 'freesurfer', href: ROUTE.LICENSE_FREESURFER },
  { key: 'atlasData', href: ROUTE.LICENSE_ATLAS_DATA },
  { key: 'privacy', href: ROUTE.PRIVACY },
] as const;

export interface SiteFooterProps {
  isHome?: boolean;
}

export const SiteFooter = ({ isHome = false }: SiteFooterProps): ReactNode => {
  const { t, i18n } = useTranslation('footer');
  const locale = useLocale();
  const variant = isHome ? 'home' : 'page';
  const stats = useVisitStats();
  const count = (value: number | undefined): string =>
    value === undefined ? t('visits.unknown') : formatCount(value, i18n.language);

  return (
    <footer className="flex flex-wrap items-start justify-between gap-8 border-t border-line bg-page px-5 py-10 text-ink md:px-12">
      <div className="flex max-w-xl flex-col gap-3.5">
        <span className="text-body font-bold">{t(`line.${variant}`)}</span>
        <p className="m-0 text-fine text-muted">{t('about')}</p>
        <nav aria-label={t('licenses')} className="flex flex-wrap gap-x-5 gap-y-2 text-fine">
          {FOOTER_LINKS.map((link) => (
            <TextLink
              key={link.key}
              href={localePath(link.href, locale)}
              underline={TEXT_LINK_UNDERLINE.ALWAYS}
            >
              {t(`links.${link.key}`)}
            </TextLink>
          ))}
        </nav>
        <div className="flex flex-wrap items-baseline gap-x-5 gap-y-2">
          <TextLink
            href={isHome ? toSectionAnchor(SECTION_ID.TOP) : localePath(ROUTE.ROOT, locale)}
            className="text-nav"
          >
            {t(`up.${variant}`)}
          </TextLink>
          <TextLink href={SOCIAL_LINK.TELEGRAM} isExternal className="text-nav">
            {t('telegram')}
          </TextLink>
        </div>
        <p className="m-0 text-fine text-muted">
          <Trans
            t={t}
            i18nKey="madeBy"
            values={{ studio: MADE_BY }}
            components={{
              studio: (
                <TextLink href={SOCIAL_LINK.STUDIO_TELEGRAM} isExternal className="text-fine" />
              ),
            }}
          />
        </p>
      </div>
      <section
        aria-label={t('visits.label')}
        className="flex flex-wrap gap-x-8 gap-y-6 text-fine text-muted"
      >
        <dl className="m-0 flex gap-8">
          <div className="flex flex-col gap-1">
            <dt className="font-semibold">{t('visits.today')}</dt>
            <dd className="m-0 text-heading-md font-extrabold text-ink">
              {count(stats.data?.today)}
            </dd>
          </div>
          <div className="flex flex-col gap-1">
            <dt className="font-semibold">{t('visits.total')}</dt>
            <dd className="m-0 text-heading-md font-extrabold text-ink">
              {count(stats.data?.total)}
            </dd>
          </div>
        </dl>
        <p className="m-0 max-w-50">{t('visits.note')}</p>
      </section>
    </footer>
  );
};
