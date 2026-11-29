'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { CORRECT_TOPIC_OPTION } from '@/entities/workbook';
import type { TopicOptionId, WorkbookTopicId } from '@/entities/workbook';
import { classNames } from '@/shared/lib';
import { OPTION_STATUS, OptionRadio, optionStatus } from '@/shared/ui';
import type { TopicQuizQuestion } from '../model/topic-quiz-state';

export interface TopicQuestionProps {
  topicId: WorkbookTopicId;
  question: TopicQuizQuestion;
  position: number;
  selected: TopicOptionId | null;
  isChecked: boolean;
  onAnswer: (option: TopicOptionId) => void;
}

export const TopicQuestion = ({
  topicId,
  question,
  position,
  selected,
  isChecked,
  onAnswer,
}: TopicQuestionProps): ReactNode => {
  const { t } = useTranslation('workbook');
  const key = `topics.${topicId}.questions.${question.id}` as const;
  const isCorrect = selected === CORRECT_TOPIC_OPTION;
  const explanation = t(`${key}.explanation`);

  return (
    <fieldset className="m-0 flex min-w-0 flex-col gap-3 border-0 p-0">
      <legend className="mb-3 p-0 text-body font-bold">
        {position}. {t(`${key}.text`)}
      </legend>
      {question.options.map((option) => (
        <OptionRadio
          key={option}
          name={`${topicId}-${question.id}`}
          value={option}
          label={t(`${key}.options.${option}`)}
          isChecked={selected === option}
          isDisabled={isChecked}
          status={
            isChecked ? optionStatus(option, selected, CORRECT_TOPIC_OPTION) : OPTION_STATUS.IDLE
          }
          onSelect={() => {
            onAnswer(option);
          }}
        />
      ))}
      {isChecked ? (
        <p className={classNames('m-0 text-small', isCorrect ? 'text-ink' : 'text-muted')}>
          {isCorrect
            ? t('topicQuiz.correct', { explanation })
            : t('topicQuiz.incorrect', {
                answer: t(`${key}.options.${CORRECT_TOPIC_OPTION}`),
                explanation,
              })}
        </p>
      ) : null}
    </fieldset>
  );
};
