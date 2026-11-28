import type { ReactNode } from 'react';

export interface LogoProps {
  href: string;
  name: string;
  tagline: string;
  label: string;
}

export const Logo = ({ href, name, tagline, label }: LogoProps): ReactNode => (
  <a href={href} aria-label={label} className="flex min-h-11 items-center gap-3 text-ink">
    <svg viewBox="0 0 30 26" aria-hidden="true" className="h-6.5 w-7.5 flex-none">
      <circle cx="6" cy="11" r="4.2" className="fill-logo-red" />
      <circle cx="15" cy="5.5" r="4.2" className="fill-logo-amber" />
      <circle cx="14" cy="17" r="4.2" className="fill-logo-green" />
      <circle cx="24" cy="10" r="4.2" className="fill-logo-blue" />
      <circle cx="22" cy="20" r="4.2" className="fill-logo-violet" />
    </svg>
    <span className="flex flex-col leading-tight">
      <span className="text-lead font-extrabold tracking-heading">{name}</span>
      <span className="text-caption font-semibold text-muted">{tagline}</span>
    </span>
  </a>
);
