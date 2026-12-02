'use client';

import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import type { WorkbookTopicId } from '@/entities/workbook';
import type { RandomSource } from '@/shared/lib';
import { Button, BUTTON_VARIANT } from '@/shared/ui';
import { useTopicQuiz } from '../model/use-topic-quiz';
import type { TopicQuizResult } from '../model/use-topic-quiz';
import { TopicQuestion } from './topic-question';

const TITLE_ID = 'topic-quiz-title';

export interface TopicQuizProps {
  topicId: WorkbookTopicId;
  random?: RandomSource;
}

const useResultMessage = (result: TopicQuizResult | null): string | null => {
  const { t } = useTranslation('workbook');
  if (result === null) {
    return null;
  }
  const { summary, isSaved } = result;
  const score =
    summary.unanswered > 0
      ? t('topicQuiz.scoreUnanswered', { ...summary })
      : t('topicQuiz.score', { ...summary });
  return `${score} ${t(isSaved ? 'topicQuiz.saved' : 'topicQuiz.notSaved')}`;
};

export const TopicQuiz = ({ topicId, random = Math.random }: TopicQuizProps): ReactNode => {
  const { t } = useTranslation('workbook');
  const quiz = useTopicQuiz(topicId, random);
  const message = useResultMessage(quiz.result);
  const resultRef = useRef<HTMLParagraphElement>(null);
  const { questions, answers, isChecked } = quiz.state;

  useEffect(() => {
    if (quiz.result !== null) {
      resultRef.current?.focus();
    }
  }, [quiz.result]);

  return (
    <section
      aria-labelledby={TITLE_ID}
      className="flex flex-col gap-6 rounded-panel border border-line p-5 md:p-6"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h3 id={TITLE_ID} className="m-0 text-heading font-extrabold tracking-heading">
          {t('topicQuiz.title')}
        </h3>
        <span className="text-small text-muted">
          {t('topicQuiz.count', { count: questions.length })}
        </span>
      </div>
      {questions.map((question, index) => (
        <TopicQuestion
          key={question.id}
          topicId={topicId}
          question={question}
          position={index + 1}
          selected={answers[question.id] ?? null}
          isChecked={isChecked}
          onAnswer={(option) => {
            quiz.answer(question.id, option);
          }}
        />
      ))}
      <div className="flex flex-wrap items-center gap-3">
        <Button disabled={isChecked} onClick={quiz.check}>
          {t('topicQuiz.check')}
        </Button>
        <Button variant={BUTTON_VARIANT.OUTLINE} onClick={quiz.retry}>
          {t('topicQuiz.retry')}
        </Button>
      </div>
      <p ref={resultRef} tabIndex={-1} className="m-0 min-h-6 text-body font-bold">
        {message}
      </p>
    </section>
  );
};
