import type { ReactNode } from 'react';

const BAR = 'rounded-full bg-line';

export const ReviewSkeleton = (): ReactNode => (
  <div
    aria-hidden="true"
    className="flex animate-pulse flex-col gap-3 border-t border-line pt-6 motion-reduce:animate-none"
  >
    <div className={`h-4 w-28 ${BAR}`} />
    <div className={`h-5 w-full ${BAR}`} />
    <div className={`h-5 w-4/5 ${BAR}`} />
    <div className={`h-3 w-24 ${BAR}`} />
  </div>
);
