'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import type { QuizMistake } from '../model/quiz-state';

export interface QuizMistakesProps {
  mistakes: readonly QuizMistake[];
}

export const QuizMistakes = ({ mistakes }: QuizMistakesProps): ReactNode => {
  const { t } = useTranslation('quiz');

  return (
    <section className="flex flex-col gap-4">
      <h3 className="m-0 text-heading font-extrabold tracking-heading">
        {t('result.mistakes.title')}
      </h3>
      <ol className="m-0 flex list-none flex-col gap-5 p-0">
        {mistakes.map(({ questionId, selected, correct }) => (
          <li key={questionId} className="flex flex-col gap-1.5 border-t border-line pt-5">
            <strong className="text-body">{t(`questions.${questionId}.text`)}</strong>
            <span className="text-body text-brand-red">
              {t('result.mistakes.selected', {
                answer: t(`questions.${questionId}.options.${selected}`),
              })}
            </span>
            <span className="text-body text-brand-green">
              {t('result.mistakes.correct', {
                answer: t(`questions.${questionId}.options.${correct}`),
              })}
            </span>
            <span className="text-small text-muted">
              {t(`questions.${questionId}.explanation`)}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
};
