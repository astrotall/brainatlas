'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Button, OptionButton, optionStatus, Panel } from '@/shared/ui';
import type { QuizControls } from '../model/use-quiz';
import { currentQuestion } from '../model/quiz-state';
import { useStepFocus } from '../model/use-step-focus';
import { QuizResult } from './quiz-result';

export interface QuizRoundProps {
  quiz: QuizControls;
}

export const QuizRound = ({ quiz }: QuizRoundProps): ReactNode => {
  const { t } = useTranslation('quiz');
  const { state } = quiz;
  const question = currentQuestion(state);
  const total = state.questions.length;
  const headingRef = useStepFocus(state.isFinished ? total : state.index);

  if (state.isFinished || question === undefined) {
    return (
      <QuizResult
        headingRef={headingRef}
        score={state.score}
        total={total}
        mistakes={state.mistakes}
        onRetry={quiz.restart}
      />
    );
  }

  const isAnswered = state.selected !== null;
  const isLast = state.index + 1 >= total;
  const explanation = t(`questions.${question.id}.explanation`);

  return (
    <Panel className="flex flex-col gap-5">
      <span className="text-small font-bold text-muted">
        {t('progress', { current: state.index + 1, total })}
      </span>
      <h2
        ref={headingRef}
        tabIndex={-1}
        className="m-0 text-heading-md font-extrabold tracking-heading"
      >
        {t(`questions.${question.id}.text`)}
      </h2>
      <div className="flex flex-col gap-3">
        {question.options.map((option) => (
          <OptionButton
            key={option}
            label={t(`questions.${question.id}.options.${option}`)}
            status={optionStatus(option, state.selected, question.correct)}
            isDisabled={isAnswered}
            onSelect={() => {
              quiz.select(option);
            }}
          />
        ))}
      </div>
      <p aria-live="polite" className="m-0 min-h-6 text-body text-muted">
        {isAnswered
          ? t(state.selected === question.correct ? 'feedback.correct' : 'feedback.incorrect', {
              explanation,
            })
          : null}
      </p>
      <Button disabled={!isAnswered} onClick={quiz.next} className="self-start">
        {isLast ? t('finish') : t('next')}
      </Button>
    </Panel>
  );
};
