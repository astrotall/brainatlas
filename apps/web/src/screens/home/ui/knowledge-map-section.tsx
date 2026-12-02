'use client';

import '../config/home-translations';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { localePath, SECTION_ID, workbookTopicPath } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { NumberedList, Section, SectionHeading } from '@/shared/ui';
import type { NumberedItem } from '@/shared/ui';
import { HOME_TOPICS, NEXT_TOPIC_IDS } from '../config/home-content';

export const KnowledgeMapSection = (): ReactNode => {
  const { t } = useTranslation('home');
  const locale = useLocale();

  const topics: NumberedItem[] = HOME_TOPICS.map(({ id, lesson }) => ({
    id,
    link: {
      href: localePath(workbookTopicPath(lesson), locale),
      label: t('map.openLesson'),
    },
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
