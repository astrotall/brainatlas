export const THEME = {
  LIGHT: 'light',
  DARK: 'dark',
} as const;

export type Theme = (typeof THEME)[keyof typeof THEME];

export const THEMES: readonly [Theme, ...Theme[]] = [THEME.LIGHT, THEME.DARK];

export const DEFAULT_THEME: Theme = THEME.LIGHT;

export const DARK_THEME_CLASS = 'dark';
