import type { ReactNode } from 'react';
import { BRAND_COLOR } from '@/shared/config';
import type { BrandColor } from '@/shared/config';
import { classNames } from '@/shared/lib';
import { TextLink } from '@/shared/ui';

const RING_CLASS: Readonly<Record<BrandColor, string>> = {
  [BRAND_COLOR.RED]: 'border-brand-red',
  [BRAND_COLOR.AMBER]: 'border-brand-amber',
  [BRAND_COLOR.GREEN]: 'border-brand-green',
  [BRAND_COLOR.BLUE]: 'border-brand-blue',
  [BRAND_COLOR.VIOLET]: 'border-brand-violet',
  [BRAND_COLOR.TERRACOTTA]: 'border-brand-terracotta',
  [BRAND_COLOR.INDIGO]: 'border-brand-indigo',
};

export interface TeamMemberLink {
  href: string;
  label: string;
  isExternal?: boolean;
}

export interface TeamMemberCardProps {
  name: string;
  role: string;
  color: BrandColor;
  avatar?: ReactNode;
  links?: readonly TeamMemberLink[];
}

export const TeamMemberCard = ({
  name,
  role,
  color,
  avatar,
  links = [],
}: TeamMemberCardProps): ReactNode => (
  <div className="flex min-w-0 flex-col gap-1.5 border-t border-line pt-6">
    {avatar ?? (
      <span
        aria-hidden="true"
        className={classNames('mb-3.5 block h-18 w-18 rounded-full border-3', RING_CLASS[color])}
      />
    )}
    <span className="text-heading font-extrabold tracking-heading">{name}</span>
    <span className="text-nav text-muted">{role}</span>
    {links.length === 0 ? null : (
      <ul className="m-0 mt-2 flex list-none flex-col gap-1 p-0 text-small">
        {links.map((link) => (
          <li key={link.href}>
            <TextLink
              href={link.href}
              isExternal={link.isExternal ?? false}
              className="max-w-full wrap-anywhere"
            >
              {link.label}
            </TextLink>
          </li>
        ))}
      </ul>
    )}
  </div>
);
