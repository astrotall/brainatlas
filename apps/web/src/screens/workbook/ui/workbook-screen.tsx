'use client';

import { useRef } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { TopicFilters, TopicSearchSuggestion, useTopicSearch } from '@/features/search-topics';
import { SiteFooter } from '@/widgets/site-footer';
import { NAV_KEY, SiteHeader } from '@/widgets/site-header';
import { TopicList } from '@/entities/topic';
import {
  isWorkbookTopicId,
  useWorkbookStore,
  useWorkbookSync,
  WORKBOOK_TOPICS,
} from '@/entities/workbook';
import { MAIN_CONTENT_ID } from '@/shared/config';
import { PageHeading, Panel, Section } from '@/shared/ui';
import { useTopicAddress } from '../model/use-topic-address';
import { LESSON_TITLE_ID, TopicLesson } from './topic-lesson';

const SINGLE_COLUMN_QUERY = '(max-width: 767px)';

const isSingleColumn = (): boolean =>
  typeof window.matchMedia === 'function' && window.matchMedia(SINGLE_COLUMN_QUERY).matches;

export const WorkbookScreen = (): ReactNode => {
  useWorkbookSync();
  const { t } = useTranslation('workbook');
  const hasHydrated = useWorkbookStore((state) => state.hasHydrated);
  const activeTopicId = useWorkbookStore((state) => state.progress.currentTopic);
  const lessonRef = useRef<HTMLDivElement>(null);
  const openTopic = useTopicAddress(lessonRef);
  const search = useTopicSearch();
  const activeTopic = WORKBOOK_TOPICS.find((topic) => topic.id === activeTopicId);
  const topics = search.shown.map((topic) => ({
    id: topic.id,
    title: t(`topics.${topic.id}.title`),
    caption: t(`categories.${topic.category}`),
  }));

  return (
    <div className="flex min-h-screen flex-col">
      <title>{t('meta.title')}</title>
      <SiteHeader activeItem={NAV_KEY.WORKBOOK} />
      <main id={MAIN_CONTENT_ID} className="flex-1">
        <Section>
          <PageHeading eyebrow={t('eyebrow')} title={t('title')} lead={t('lead')} />
          <div className="flex flex-col gap-3">
            <TopicFilters search={search} />
            <p className="m-0 text-small text-muted">{t('hint')}</p>
          </div>
          <div className="grid items-start gap-6 md:grid-cols-[18rem_minmax(0,1fr)]">
            <Panel className="flex flex-col gap-4">
              <TopicList
                label={t('list.title')}
                count={t('list.count', { shown: topics.length, total: WORKBOOK_TOPICS.length })}
                topics={topics}
                selectedId={hasHydrated ? activeTopicId : null}
                onSelect={(topicId) => {
                  if (isWorkbookTopicId(topicId)) {
                    openTopic(topicId);
                    lessonRef.current?.focus({ preventScroll: true });
                    if (isSingleColumn()) {
                      lessonRef.current?.scrollIntoView({ block: 'start' });
                    }
                  }
                }}
              />
              {topics.length === 0 ? (
                <p className="m-0 text-small text-muted">{t('list.empty')}</p>
              ) : null}
              <TopicSearchSuggestion search={search} />
            </Panel>
            <section
              ref={lessonRef}
              tabIndex={-1}
              aria-labelledby={LESSON_TITLE_ID}
              className="min-w-0 scroll-mt-24"
            >
              {hasHydrated && activeTopic !== undefined ? (
                <TopicLesson key={activeTopic.id} topic={activeTopic} />
              ) : (
                <div
                  aria-hidden="true"
                  className="min-h-160 rounded-panel border border-line bg-card"
                />
              )}
            </section>
          </div>
        </Section>
      </main>
      <SiteFooter />
    </div>
  );
};
