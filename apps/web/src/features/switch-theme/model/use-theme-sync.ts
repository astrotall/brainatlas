import { useEffect } from 'react';
import { DARK_THEME_CLASS, THEME } from '@/shared/config';
import { useThemeStore } from './theme-store';

export const useThemeSync = (): void => {
  const theme = useThemeStore((state) => state.theme);
  const hasHydrated = useThemeStore((state) => state.hasHydrated);

  useEffect(() => {
    void useThemeStore.persist.rehydrate();
  }, []);

  useEffect(() => {
    if (hasHydrated) {
      document.documentElement.classList.toggle(DARK_THEME_CLASS, theme === THEME.DARK);
    }
  }, [hasHydrated, theme]);
};
