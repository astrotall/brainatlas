import type { ReactNode } from 'react';

export interface TurnstilePlaceholderProps {
  label: string;
}

export const TurnstilePlaceholder = ({ label }: TurnstilePlaceholderProps): ReactNode => (
  <div className="flex min-h-14 items-center rounded-panel border border-dashed border-line px-4 text-fine font-semibold text-muted">
    {label}
  </div>
);
