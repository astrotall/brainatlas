import { useState } from 'react';
import { useWorkbookStore } from '@/entities/workbook';
import type { TopicOptionId, TopicQuestionId, WorkbookTopicId } from '@/entities/workbook';
import type { RandomSource } from '@/shared/lib';
import { answerQuestion, createTopicRound, summarizeRound } from './topic-quiz-state';
import type { TopicQuizState, TopicQuizSummary } from './topic-quiz-state';

export interface TopicQuizResult {
  summary: TopicQuizSummary;
  isSaved: boolean;
}

export interface TopicQuizControls {
  state: TopicQuizState;
  result: TopicQuizResult | null;
  answer: (questionId: TopicQuestionId, option: TopicOptionId) => void;
  check: () => void;
  retry: () => void;
}

export const useTopicQuiz = (topicId: WorkbookTopicId, random: RandomSource): TopicQuizControls => {
  const recordScore = useWorkbookStore((store) => store.recordScore);
  const [state, setState] = useState<TopicQuizState>(() => createTopicRound(random));
  const [result, setResult] = useState<TopicQuizResult | null>(null);

  return {
    state,
    result,
    answer: (questionId, option) => {
      setState((current) => answerQuestion(current, questionId, option));
    },
    check: () => {
      if (state.isChecked) {
        return;
      }
      const summary = summarizeRound(state);
      setState({ ...state, isChecked: true });
      setResult({ summary, isSaved: recordScore(topicId, summary.percent) });
    },
    retry: () => {
      setState(createTopicRound(random));
      setResult(null);
    },
  };
};
