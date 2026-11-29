'use client';

import type { ReactNode } from 'react';
import type { RandomSource } from '@/shared/lib';
import { useQuiz } from '../model/use-quiz';
import { QuizRound } from './quiz-round';

export interface LiveQuizProps {
  random: RandomSource;
}

export const LiveQuiz = ({ random }: LiveQuizProps): ReactNode => {
  const quiz = useQuiz(random);
  return <QuizRound quiz={quiz} />;
};
