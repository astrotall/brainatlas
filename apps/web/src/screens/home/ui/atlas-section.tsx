'use client';

import '../config/home-translations';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { localePath, ROUTE, SECTION_ID } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import {
  BUTTON_VARIANT,
  ButtonLink,
  NUMBERED_LIST_LAYOUT,
  NumberedList,
  Panel,
  Section,
  SectionHeading,
  Stat,
} from '@/shared/ui';
import type { NumberedItem } from '@/shared/ui';
import { ATLAS_STATS, ATLAS_STEP_IDS } from '../config/home-content';

export const AtlasSection = (): ReactNode => {
  const { t } = useTranslation('home');
  const locale = useLocale();

  const steps: NumberedItem[] = ATLAS_STEP_IDS.map((id) => ({
    id,
    title: t(`atlas.steps.${id}.title`),
    text: t(`atlas.steps.${id}.text`),
  }));

  return (
    <Section id={SECTION_ID.ATLAS}>
      <div className="flex flex-wrap items-end justify-between gap-x-16 gap-y-8">
        <SectionHeading title={t('atlas.title')} intro={t('atlas.intro')} />
        <div className="flex flex-wrap gap-x-6 gap-y-4 sm:gap-x-10">
          {ATLAS_STATS.map((stat) => (
            <Stat key={stat.id} value={stat.value} label={t(`atlas.stats.${stat.id}`)} />
          ))}
        </div>
      </div>
      <NumberedList items={steps} layout={NUMBERED_LIST_LAYOUT.STEPS} />
      <Panel className="flex flex-wrap items-center justify-between gap-x-12 gap-y-6">
        <div className="flex max-w-xl flex-col gap-2.5">
          <h3 className="m-0 text-heading-lg font-extrabold tracking-heading">
            {t('atlas.book.title')}
          </h3>
          <p className="m-0 text-body text-muted">{t('atlas.book.text')}</p>
        </div>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          <ButtonLink href={localePath(ROUTE.WORKBOOK, locale)}>{t('atlas.book.open')}</ButtonLink>
          <ButtonLink href={localePath(ROUTE.KIRA, locale)} variant={BUTTON_VARIANT.GHOST}>
            {t('atlas.book.quiz')}
          </ButtonLink>
        </div>
      </Panel>
    </Section>
  );
};
