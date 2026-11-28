import type { ReactNode } from 'react';
import { ShowcaseItem } from './showcase-item';
import { ShowcaseSection } from './showcase-section';

const COLORS = [
  ['page', 'bg-page'],
  ['ink', 'bg-ink'],
  ['muted', 'bg-muted'],
  ['line', 'bg-line'],
  ['card', 'bg-card'],
  ['accent', 'bg-accent'],
  ['on-accent', 'bg-on-accent'],
  ['brand-red', 'bg-brand-red'],
  ['brand-amber', 'bg-brand-amber'],
  ['brand-green', 'bg-brand-green'],
  ['brand-blue', 'bg-brand-blue'],
  ['brand-violet', 'bg-brand-violet'],
] as const;

const TYPE_SCALE = [
  ['text-display', 'text-display font-extrabold tracking-display'],
  ['text-title', 'text-title font-extrabold tracking-title'],
  ['text-heading-lg', 'text-heading-lg font-extrabold tracking-heading'],
  ['text-heading-md', 'text-heading-md font-extrabold tracking-heading'],
  ['text-heading', 'text-heading font-extrabold tracking-heading'],
  ['text-lead', 'text-lead'],
  ['text-body', 'text-body'],
  ['text-nav', 'text-nav font-semibold'],
  ['text-small', 'text-small'],
  ['text-fine', 'text-fine'],
  ['text-caption', 'text-caption font-semibold'],
] as const;

export const TokensSection = (): ReactNode => (
  <ShowcaseSection title="Tokens">
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6">
      {COLORS.map(([name, className]) => (
        <ShowcaseItem key={name} name={name}>
          <span className={`block h-14 rounded-panel border border-line ${className}`} />
        </ShowcaseItem>
      ))}
    </div>
    <div className="flex flex-col gap-4">
      {TYPE_SCALE.map(([name, className]) => (
        <ShowcaseItem key={name} name={name}>
          <span className={className}>Мозг — система, которую можно изучить</span>
        </ShowcaseItem>
      ))}
    </div>
  </ShowcaseSection>
);
