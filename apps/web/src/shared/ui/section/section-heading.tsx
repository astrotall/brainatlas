import type { ReactNode } from 'react';

export interface SectionHeadingProps {
  title: string;
  intro?: string;
}

export const SectionHeading = ({ title, intro }: SectionHeadingProps): ReactNode => (
  <div className="flex flex-col gap-3.5">
    <h2 className="m-0 max-w-heading text-title-sm font-extrabold tracking-title md:text-title">
      {title}
    </h2>
    {intro === undefined ? null : (
      <p className="m-0 max-w-intro text-lead-sm text-muted">{intro}</p>
    )}
  </div>
);
