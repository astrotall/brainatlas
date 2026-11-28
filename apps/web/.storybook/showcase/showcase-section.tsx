import type { ReactNode } from 'react';

export interface ShowcaseSectionProps {
  title: string;
  children: ReactNode;
}

export const ShowcaseSection = ({ title, children }: ShowcaseSectionProps): ReactNode => (
  <section className="flex flex-col gap-6 border-t border-line px-5 py-10 md:px-12">
    <h2 className="m-0 text-caption font-bold tracking-heading text-muted uppercase">{title}</h2>
    {children}
  </section>
);
