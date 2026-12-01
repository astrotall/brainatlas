import type { ReactNode } from 'react';

export interface StatProps {
  value: string;
  label: string;
}

export const Stat = ({ value, label }: StatProps): ReactNode => (
  <div className="flex flex-col gap-0.5">
    <span className="text-stat-sm font-extrabold tracking-title md:text-stat">{value}</span>
    <span className="text-small whitespace-pre-line text-muted">{label}</span>
  </div>
);
