import { classNames } from '@/shared/lib';

export const BUTTON_VARIANT = {
  PRIMARY: 'primary',
  OUTLINE: 'outline',
  GHOST: 'ghost',
} as const;

export type ButtonVariant = (typeof BUTTON_VARIANT)[keyof typeof BUTTON_VARIANT];

export const BUTTON_SIZE = {
  MEDIUM: 'medium',
  SMALL: 'small',
  ICON: 'icon',
} as const;

export type ButtonSize = (typeof BUTTON_SIZE)[keyof typeof BUTTON_SIZE];

const BASE =
  'inline-flex cursor-pointer items-center justify-center gap-2 rounded-full font-bold transition-opacity disabled:cursor-not-allowed disabled:opacity-50';

const VARIANT_CLASS: Readonly<Record<ButtonVariant, string>> = {
  [BUTTON_VARIANT.PRIMARY]: 'border-0 bg-accent text-on-accent hover:opacity-90',
  [BUTTON_VARIANT.OUTLINE]: 'border border-muted/60 bg-card text-ink hover:border-ink',
  [BUTTON_VARIANT.GHOST]:
    'border-0 bg-transparent text-ink underline underline-offset-5 hover:no-underline',
};

const SIZE_CLASS: Readonly<Record<ButtonSize, string>> = {
  [BUTTON_SIZE.MEDIUM]: 'min-h-13 text-body',
  [BUTTON_SIZE.SMALL]: 'min-h-11 text-fine',
  [BUTTON_SIZE.ICON]: 'h-11 w-11 flex-none',
};

const SIZE_PADDING_CLASS: Readonly<Record<ButtonSize, string>> = {
  [BUTTON_SIZE.MEDIUM]: 'px-7',
  [BUTTON_SIZE.SMALL]: 'px-4',
  [BUTTON_SIZE.ICON]: '',
};

export interface ButtonStyleOptions {
  variant: ButtonVariant;
  size: ButtonSize;
}

export const buttonClassName = ({ variant, size }: ButtonStyleOptions): string =>
  classNames(
    BASE,
    SIZE_CLASS[size],
    variant !== BUTTON_VARIANT.GHOST && SIZE_PADDING_CLASS[size],
    VARIANT_CLASS[variant],
  );
