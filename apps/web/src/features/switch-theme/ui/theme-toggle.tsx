'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { THEME } from '@/shared/config';
import { classNames } from '@/shared/lib';
import { Button, BUTTON_SIZE, BUTTON_VARIANT } from '@/shared/ui';
import { useThemeStore } from '../model/theme-store';
import { ThemeIcon } from './theme-icon';

export const ThemeToggle = (): ReactNode => {
  const { t } = useTranslation('common');
  const theme = useThemeStore((state) => state.theme);
  const hasHydrated = useThemeStore((state) => state.hasHydrated);
  const toggleTheme = useThemeStore((state) => state.toggleTheme);

  const isDark = theme === THEME.DARK;

  return (
    <Button
      variant={BUTTON_VARIANT.GHOST}
      size={BUTTON_SIZE.ICON}
      aria-label={isDark ? t('theme.toLight') : t('theme.toDark')}
      onClick={toggleTheme}
      className={classNames(!hasHydrated && 'invisible')}
    >
      <ThemeIcon isDark={isDark} />
    </Button>
  );
};
