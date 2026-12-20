'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { useQuestionStats } from '@/entities/question';
import { formatCount } from '@/shared/lib';
import { Panel } from '@/shared/ui';

const UNKNOWN_COUNT = '—';

export const QuestionCounter = (): ReactNode => {
  const { t, i18n } = useTranslation('question');
  const stats = useQuestionStats();
  const total = stats.data?.total;

  return (
    <Panel className="flex flex-col gap-2">
      <span className="text-small font-bold text-muted">{t('counter.label')}</span>
      <span aria-live="polite" className="text-stat-sm font-extrabold tracking-title">
        {total === undefined ? UNKNOWN_COUNT : formatCount(total, i18n.language)}
      </span>
      <p className="m-0 text-small text-muted">{t('counter.note')}</p>
    </Panel>
  );
};
