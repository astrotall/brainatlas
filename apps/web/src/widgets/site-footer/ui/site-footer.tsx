'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { useVisitStats } from '@/entities/visit';
import { PUBLIC_FILE, ROUTE, SECTION_ID, toPublicPath, toSectionAnchor } from '@/shared/config';
import { formatCount } from '@/shared/lib';
import { TEXT_LINK_UNDERLINE, TextLink } from '@/shared/ui';

const LICENSE_FILES = [PUBLIC_FILE.FREESURFER_LICENSE, PUBLIC_FILE.ATLAS_DATA_LICENSE] as const;

export interface SiteFooterProps {
  isHome?: boolean;
}

export const SiteFooter = ({ isHome = false }: SiteFooterProps): ReactNode => {
  const { t, i18n } = useTranslation('footer');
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
          {LICENSE_FILES.map((file) => (
            <TextLink key={file} href={toPublicPath(file)} underline={TEXT_LINK_UNDERLINE.ALWAYS}>
              {file}
            </TextLink>
          ))}
          <TextLink href={ROUTE.LICENSES} underline={TEXT_LINK_UNDERLINE.ALWAYS}>
            {t('allLicenses')}
          </TextLink>
        </nav>
        <TextLink href={isHome ? toSectionAnchor(SECTION_ID.TOP) : ROUTE.ROOT} className="text-nav">
          {t(`up.${variant}`)}
        </TextLink>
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
