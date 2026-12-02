'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { TopicNotes } from '@/features/edit-topic-note';
import { TopicQuiz } from '@/features/take-topic-quiz';
import { bestScore, KEY_IDEAS, useWorkbookStore } from '@/entities/workbook';
import type { WorkbookTopic } from '@/entities/workbook';
import { atlasModePath } from '@/shared/config';
import { BUTTON_VARIANT, ButtonLink, Icon, ICON, Panel } from '@/shared/ui';
import { TOPIC_ATLAS_MODE } from '../config/topic-atlas';

export const LESSON_TITLE_ID = 'lesson-title';

export interface TopicLessonProps {
  topic: WorkbookTopic;
}

export const TopicLesson = ({ topic }: TopicLessonProps): ReactNode => {
  const { t } = useTranslation('workbook');
  const best = useWorkbookStore((state) => bestScore(state.progress, topic.id));
  const atlasMode = TOPIC_ATLAS_MODE[topic.id];
  const key = `topics.${topic.id}` as const;

  return (
    <Panel className="flex min-w-0 flex-col gap-8">
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="rounded-full border border-line px-3 py-1 text-fine font-bold">
            {t(`categories.${topic.category}`)}
          </span>
          <span className="text-small text-muted">
            {best === null ? t('lesson.notTaken') : t('lesson.best', { percent: best })}
          </span>
        </div>
        <h2 id={LESSON_TITLE_ID} className="m-0 text-title-sm font-extrabold tracking-title">
          {t(`${key}.title`)}
        </h2>
        <p className="m-0 text-lead-sm text-muted">{t(`${key}.intro`)}</p>
        <p className="m-0 text-body">{t(`${key}.body`)}</p>
        {atlasMode === undefined ? null : (
          <ButtonLink
            href={atlasModePath(atlasMode)}
            variant={BUTTON_VARIANT.OUTLINE}
            className="self-start"
          >
            {t('lesson.atlas')}
          </ButtonLink>
        )}
      </div>
      <div className="flex flex-col gap-3">
        <h3 className="m-0 text-heading font-extrabold tracking-heading">{t('lesson.keyIdeas')}</h3>
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {KEY_IDEAS.map((idea) => (
            <li key={idea} className="flex gap-3 border-t border-line pt-2 text-body">
              <Icon name={ICON.CHECK} className="mt-1 h-4 w-4 flex-none text-brand-green" />
              <span>{t(`${key}.keyIdeas.${idea}`)}</span>
            </li>
          ))}
        </ul>
      </div>
      <div className="flex flex-col gap-2 rounded-panel bg-page p-5">
        <strong className="text-body">{t('lesson.examTitle')}</strong>
        <p className="m-0 text-small text-muted">{t(`${key}.exam`)}</p>
        <p className="m-0 text-small text-muted">{t('lesson.examNote')}</p>
      </div>
      <TopicQuiz key={`quiz-${topic.id}`} topicId={topic.id} />
      <TopicNotes key={`notes-${topic.id}`} topicId={topic.id} />
    </Panel>
  );
};
