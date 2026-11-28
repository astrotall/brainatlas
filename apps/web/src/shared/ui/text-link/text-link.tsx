import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import { classNames } from '@/shared/lib';

export const TEXT_LINK_UNDERLINE = {
  ALWAYS: 'always',
  HOVER: 'hover',
} as const;

export type TextLinkUnderline = (typeof TEXT_LINK_UNDERLINE)[keyof typeof TEXT_LINK_UNDERLINE];

const UNDERLINE_CLASS: Readonly<Record<TextLinkUnderline, string>> = {
  [TEXT_LINK_UNDERLINE.ALWAYS]: 'underline hover:no-underline',
  [TEXT_LINK_UNDERLINE.HOVER]: 'no-underline hover:underline',
};

const EXTERNAL_LINK_REL = 'noopener noreferrer';

export interface TextLinkProps extends ComponentPropsWithoutRef<'a'> {
  href: string;
  isExternal?: boolean;
  underline?: TextLinkUnderline;
}

export const TextLink = ({
  isExternal = false,
  underline = TEXT_LINK_UNDERLINE.HOVER,
  className,
  children,
  ...props
}: TextLinkProps): ReactNode => (
  <a
    className={classNames(
      'inline-flex min-h-11 items-center gap-1 font-bold text-ink underline-offset-5',
      UNDERLINE_CLASS[underline],
      className,
    )}
    {...(isExternal ? { target: '_blank', rel: EXTERNAL_LINK_REL } : {})}
    {...props}
  >
    {children}
    {isExternal ? <span aria-hidden="true">↗</span> : null}
  </a>
);
