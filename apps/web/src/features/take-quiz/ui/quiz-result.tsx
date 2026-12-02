'use client';

import type { ReactNode, RefObject } from 'react';
import { useTranslation } from 'react-i18next';
import { localePath, ROUTE } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { Button, BUTTON_VARIANT, ButtonLink, Panel } from '@/shared/ui';
import type { QuizMistake } from '../model/quiz-state';
import { QuizMistakes } from './quiz-mistakes';

export interface QuizResultProps {
  headingRef: RefObject<HTMLHeadingElement | null>;
  score: number;
  total: number;
  mistakes: readonly QuizMistake[];
  onRetry: () => void;
}

export const QuizResult = ({
  headingRef,
  score,
  total,
  mistakes,
  onRetry,
}: QuizResultProps): ReactNode => {
  const { t } = useTranslation('quiz');
  const locale = useLocale();

  return (
    <Panel className="flex flex-col gap-8">
      <div className="flex flex-col gap-4">
        <h2
          ref={headingRef}
          tabIndex={-1}
          className="m-0 text-heading-lg font-extrabold tracking-heading"
        >
          {t('result.title')}
        </h2>
        <p className="m-0 text-lead-sm text-muted">{t('result.score', { score, total })}</p>
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={onRetry}>{t('result.retry')}</Button>
          <ButtonLink href={localePath(ROUTE.WORKBOOK, locale)} variant={BUTTON_VARIANT.OUTLINE}>
            {t('result.openBook')}
          </ButtonLink>
        </div>
      </div>
      {mistakes.length > 0 ? <QuizMistakes mistakes={mistakes} /> : null}
    </Panel>
  );
};
