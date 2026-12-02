import type { QuizOptionId, QuizQuestion, QuizQuestionId } from '../config/quiz-questions';
import { shuffle } from '@/shared/lib';
import type { RandomSource } from '@/shared/lib';

export interface QuizMistake {
  questionId: QuizQuestionId;
  selected: QuizOptionId;
  correct: QuizOptionId;
}

export interface QuizState {
  questions: readonly QuizQuestion[];
  index: number;
  selected: QuizOptionId | null;
  score: number;
  mistakes: readonly QuizMistake[];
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
  mistakes: [],
  isFinished: false,
});

export const currentQuestion = (state: QuizState): QuizQuestion | undefined =>
  state.questions[state.index];

const advance = (state: QuizState): QuizState => {
  const question = currentQuestion(state);
  if (state.selected === null || question === undefined) {
    return state;
  }
  const { id: questionId, correct } = question;
  const isCorrect = state.selected === correct;
  const answered: QuizState = isCorrect
    ? { ...state, score: state.score + 1 }
    : {
        ...state,
        mistakes: [...state.mistakes, { questionId, selected: state.selected, correct }],
      };
  const isLast = state.index + 1 >= state.questions.length;
  return isLast
    ? { ...answered, isFinished: true }
    : { ...answered, index: state.index + 1, selected: null };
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
