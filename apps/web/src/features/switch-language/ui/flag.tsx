import { useId } from 'react';
import type { ReactNode } from 'react';
import { LOCALE } from '@/shared/config';
import type { Locale } from '@/shared/config';

export interface FlagProps {
  locale: Locale;
}

const FLAG_CLASS = 'h-4 w-6 rounded-xs ring-1 ring-line';

export const Flag = ({ locale }: FlagProps): ReactNode => {
  const clipId = useId();

  if (locale === LOCALE.RU) {
    return (
      <svg viewBox="0 0 9 6" aria-hidden="true" preserveAspectRatio="none" className={FLAG_CLASS}>
        <rect width="9" height="2" className="fill-flag-white" />
        <rect y="2" width="9" height="2" className="fill-flag-blue" />
        <rect y="4" width="9" height="2" className="fill-flag-red" />
      </svg>
    );
  }

  return (
    <svg viewBox="0 0 60 40" aria-hidden="true" preserveAspectRatio="none" className={FLAG_CLASS}>
      <clipPath id={clipId}>
        <path d="M30 20h30v20zv20H0zH0V0zV0h30z" />
      </clipPath>
      <rect width="60" height="40" className="fill-flag-navy" />
      <path d="M0 0l60 40M60 0L0 40" strokeWidth="8" className="stroke-flag-white" />
      <path
        d="M0 0l60 40M60 0L0 40"
        strokeWidth="5"
        clipPath={`url(#${clipId})`}
        className="stroke-flag-crimson"
      />
      <path d="M30 0v40M0 20h60" strokeWidth="12" className="stroke-flag-white" />
      <path d="M30 0v40M0 20h60" strokeWidth="7" className="stroke-flag-crimson" />
    </svg>
  );
};
