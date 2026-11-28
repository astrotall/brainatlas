import type { ReactNode } from 'react';

export const NotFoundRings = (): ReactNode => (
  <svg viewBox="0 0 400 400" aria-hidden="true" className="h-auto w-40 md:w-55">
    <circle cx="200" cy="200" r="150" fill="none" strokeWidth="3" className="stroke-line" />
    <circle
      cx="200"
      cy="200"
      r="100"
      fill="none"
      strokeWidth="3"
      strokeDasharray="4 14"
      className="stroke-accent"
    />
    <circle cx="290" cy="110" r="12" className="fill-accent" />
  </svg>
);
