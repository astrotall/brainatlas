import type { QuizOptionId, QuizQuestion } from '../config/quiz-questions';
import { shuffle } from '@/shared/lib';
import type { RandomSource } from '@/shared/lib';

export interface QuizState {
  questions: readonly QuizQuestion[];
  index: number;
  selected: QuizOptionId | null;
  score: number;
  isFinished: boolean;
}

export const QUIZ_ACTION = {
  SELECT: 'select',
  NEXT: 'next',
  RESTART: 'restart',
} as const;

export type QuizAction =
  | { type: typeof QUIZ_ACTION.SELECT; option: QuizOptionId }
  | { type: typeof QUIZ_ACTION.NEXT }
  | { type: typeof QUIZ_ACTION.RESTART; state: QuizState };

export const createRound = (
  questions: readonly QuizQuestion[],
  random: RandomSource,
): QuizState => ({
  questions: shuffle(questions, random).map((question) => ({
    ...question,
    options: shuffle(question.options, random),
  })),
  index: 0,
  selected: null,
  score: 0,
  isFinished: false,
});

export const currentQuestion = (state: QuizState): QuizQuestion | undefined =>
  state.questions[state.index];

const advance = (state: QuizState): QuizState => {
  const question = currentQuestion(state);
  if (state.selected === null || question === undefined) {
    return state;
  }
  const score = state.score + (state.selected === question.correct ? 1 : 0);
  const isLast = state.index + 1 >= state.questions.length;
  return isLast
    ? { ...state, score, isFinished: true }
    : { ...state, score, index: state.index + 1, selected: null };
};

export const quizReducer = (state: QuizState, action: QuizAction): QuizState => {
  if (action.type === QUIZ_ACTION.RESTART) {
    return action.state;
  }
  if (state.isFinished) {
    return state;
  }
  if (action.type === QUIZ_ACTION.SELECT) {
    return state.selected === null ? { ...state, selected: action.option } : state;
  }
  return advance(state);
};
