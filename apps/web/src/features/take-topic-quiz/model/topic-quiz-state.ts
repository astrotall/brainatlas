import { CORRECT_TOPIC_OPTION, TOPIC_OPTIONS, TOPIC_QUESTIONS } from '@/entities/workbook';
import type { TopicOptionId, TopicQuestionId } from '@/entities/workbook';
import { shuffle } from '@/shared/lib';
import type { RandomSource } from '@/shared/lib';

export interface TopicQuizQuestion {
  id: TopicQuestionId;
  options: readonly TopicOptionId[];
}

export interface TopicQuizState {
  questions: readonly TopicQuizQuestion[];
  answers: Readonly<Partial<Record<TopicQuestionId, TopicOptionId>>>;
  isChecked: boolean;
}

export interface TopicQuizSummary {
  score: number;
  total: number;
  unanswered: number;
  percent: number;
}

const FULL_PERCENT = 100;

export const createTopicRound = (random: RandomSource): TopicQuizState => ({
  questions: shuffle(TOPIC_QUESTIONS, random).map((id) => ({
    id,
    options: shuffle(TOPIC_OPTIONS, random),
  })),
  answers: {},
  isChecked: false,
});

export const answerQuestion = (
  state: TopicQuizState,
  questionId: TopicQuestionId,
  option: TopicOptionId,
): TopicQuizState =>
  state.isChecked ? state : { ...state, answers: { ...state.answers, [questionId]: option } };

export const summarizeRound = (state: TopicQuizState): TopicQuizSummary => {
  const total = state.questions.length;
  const chosen = state.questions.map((question) => state.answers[question.id]);
  const score = chosen.filter((option) => option === CORRECT_TOPIC_OPTION).length;
  const unanswered = chosen.filter((option) => option === undefined).length;
  return {
    score,
    total,
    unanswered,
    percent: total === 0 ? 0 : Math.round((score / total) * FULL_PERCENT),
  };
};
