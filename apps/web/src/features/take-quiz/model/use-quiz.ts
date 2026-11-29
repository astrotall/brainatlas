import { useReducer } from 'react';
import { QUIZ_QUESTIONS } from '../config/quiz-questions';
import type { QuizOptionId } from '../config/quiz-questions';
import type { RandomSource } from '@/shared/lib';
import { createRound, QUIZ_ACTION, quizReducer } from './quiz-state';
import type { QuizState } from './quiz-state';

export interface QuizControls {
  state: QuizState;
  select: (option: QuizOptionId) => void;
  next: () => void;
  restart: () => void;
}

export const useQuiz = (random: RandomSource): QuizControls => {
  const [state, dispatch] = useReducer(quizReducer, QUIZ_QUESTIONS, (questions) =>
    createRound(questions, random),
  );

  return {
    state,
    select: (option) => {
      dispatch({ type: QUIZ_ACTION.SELECT, option });
    },
    next: () => {
      dispatch({ type: QUIZ_ACTION.NEXT });
    },
    restart: () => {
      dispatch({ type: QUIZ_ACTION.RESTART, state: createRound(QUIZ_QUESTIONS, random) });
    },
  };
};
