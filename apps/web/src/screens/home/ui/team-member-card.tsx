import type { ReactNode } from 'react';
import { BRAND_COLOR } from '@/shared/config';
import type { BrandColor } from '@/shared/config';
import { classNames } from '@/shared/lib';

const RING_CLASS: Readonly<Record<BrandColor, string>> = {
  [BRAND_COLOR.RED]: 'border-brand-red',
  [BRAND_COLOR.AMBER]: 'border-brand-amber',
  [BRAND_COLOR.GREEN]: 'border-brand-green',
  [BRAND_COLOR.BLUE]: 'border-brand-blue',
  [BRAND_COLOR.VIOLET]: 'border-brand-violet',
};

export interface TeamMemberCardProps {
  name: string;
  role: string;
  color: BrandColor;
}

export const TeamMemberCard = ({ name, role, color }: TeamMemberCardProps): ReactNode => (
  <div className="flex flex-col gap-1.5 border-t border-line pt-6">
    <span
      aria-hidden="true"
      className={classNames('mb-3.5 block h-18 w-18 rounded-full border-3', RING_CLASS[color])}
    />
    <span className="text-heading font-extrabold tracking-heading">{name}</span>
    <span className="text-nav text-muted">{role}</span>
  </div>
);
