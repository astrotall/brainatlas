'use client';

import '../config/home-translations';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SECTION_ID } from '@/shared/config';
import { NumberedList, Section, SectionHeading } from '@/shared/ui';
import type { NumberedItem } from '@/shared/ui';
import { HOME_TOPIC_IDS, NEXT_TOPIC_IDS } from '../config/home-content';

export const KnowledgeMapSection = (): ReactNode => {
  const { t } = useTranslation('home');

  const topics: NumberedItem[] = HOME_TOPIC_IDS.map((id) => ({
    id,
    title: t(`map.topics.${id}.title`),
    text: t(`map.topics.${id}.text`),
  }));
  const nextTopics: NumberedItem[] = NEXT_TOPIC_IDS.map((id) => ({
    id,
    title: t(`next.topics.${id}.title`),
    text: t(`next.topics.${id}.text`),
  }));

  return (
    <>
      <Section id={SECTION_ID.COURSE}>
        <SectionHeading title={t('map.title')} intro={t('map.intro')} />
        <NumberedList items={topics} />
        <p className="m-0 max-w-heading text-small text-muted">{t('map.disclaimer')}</p>
      </Section>
      <Section>
        <SectionHeading title={t('next.title')} intro={t('next.intro')} />
        <NumberedList items={nextTopics} />
      </Section>
    </>
  );
};
