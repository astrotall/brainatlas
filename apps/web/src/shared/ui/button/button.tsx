import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import { classNames } from '@/shared/lib';
import { BUTTON_SIZE, BUTTON_VARIANT, buttonClassName } from './button-styles';
import type { ButtonSize, ButtonVariant } from './button-styles';

export interface ButtonProps extends ComponentPropsWithoutRef<'button'> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

export const Button = ({
  variant = BUTTON_VARIANT.PRIMARY,
  size = BUTTON_SIZE.MEDIUM,
  type = 'button',
  className,
  ...props
}: ButtonProps): ReactNode => (
  <button
    type={type}
    className={classNames(buttonClassName({ variant, size }), className)}
    {...props}
  />
);
