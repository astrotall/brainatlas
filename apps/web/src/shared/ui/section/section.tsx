import type { ReactNode } from 'react';

export interface SectionProps {
  id?: string;
  children: ReactNode;
}

export const Section = ({ id, children }: SectionProps): ReactNode => (
  <section id={id} className="flex justify-center px-5 py-12 md:px-12 md:py-18">
    <div className="flex w-full max-w-content flex-col gap-10 *:reveal-on-scroll">{children}</div>
  </section>
);
