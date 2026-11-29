import type { ReactNode } from 'react';
import { Button, Panel } from '@/shared/ui';

export interface QuizResultProps {
  title: string;
  score: string;
  retryLabel: string;
  onRetry: () => void;
}

export const QuizResult = ({ title, score, retryLabel, onRetry }: QuizResultProps): ReactNode => (
  <Panel className="flex flex-col items-start gap-4">
    <h2 className="m-0 text-heading-lg font-extrabold tracking-heading" role="status">
      {title}
    </h2>
    <p className="m-0 text-lead-sm text-muted">{score}</p>
    <Button onClick={onRetry}>{retryLabel}</Button>
  </Panel>
);
