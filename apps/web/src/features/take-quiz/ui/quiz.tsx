'use client';

import type { ReactNode } from 'react';
import type { RandomSource } from '@/shared/lib';
import { useIsClient } from '@/shared/lib';
import { LiveQuiz } from './live-quiz';

export interface QuizProps {
  random?: RandomSource;
}

export const Quiz = ({ random = Math.random }: QuizProps): ReactNode => {
  const isClient = useIsClient();

  return isClient ? (
    <LiveQuiz random={random} />
  ) : (
    <div aria-hidden="true" className="min-h-112 rounded-panel border border-line bg-card" />
  );
};
