import type { ReactNode } from 'react';

export interface PageHeadingProps {
  title: string;
  eyebrow?: string;
  lead?: string;
}

export const PageHeading = ({ title, eyebrow, lead }: PageHeadingProps): ReactNode => (
  <div className="flex max-w-heading animate-rise-in flex-col gap-6 motion-reduce:animate-none">
    {eyebrow === undefined ? null : (
      <span className="text-nav font-bold text-muted">{eyebrow}</span>
    )}
    <h1 className="m-0 text-display-sm font-extrabold tracking-display md:text-display">{title}</h1>
    {lead === undefined ? null : (
      <p className="m-0 max-w-intro text-lead-sm text-muted md:text-lead">{lead}</p>
    )}
  </div>
);
