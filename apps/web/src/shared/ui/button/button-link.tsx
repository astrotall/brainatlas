import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import { classNames } from '@/shared/lib';
import { BUTTON_SIZE, BUTTON_VARIANT, buttonClassName } from './button-styles';
import type { ButtonSize, ButtonVariant } from './button-styles';

export interface ButtonLinkProps extends ComponentPropsWithoutRef<'a'> {
  href: string;
  variant?: ButtonVariant;
  size?: ButtonSize;
}

export const ButtonLink = ({
  variant = BUTTON_VARIANT.PRIMARY,
  size = BUTTON_SIZE.MEDIUM,
  className,
  ...props
}: ButtonLinkProps): ReactNode => (
  <a className={classNames(buttonClassName({ variant, size }), className)} {...props} />
);
