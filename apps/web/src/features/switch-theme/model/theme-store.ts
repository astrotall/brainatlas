import { z } from 'zod';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { DEFAULT_THEME, STORAGE_KEY, THEME, THEMES } from '@/shared/config';
import type { Theme } from '@/shared/config';
import { createRawStringStorage } from '@/shared/lib';

const themeSchema = z.enum(THEMES);

interface PersistedTheme {
  theme: Theme;
}

interface ThemeState extends PersistedTheme {
  hasHydrated: boolean;
  toggleTheme: () => void;
  markHydrated: () => void;
}

const parseTheme = (raw: string): PersistedTheme => {
  const result = themeSchema.safeParse(raw);
  return { theme: result.success ? result.data : DEFAULT_THEME };
};

export const useThemeStore = create<ThemeState>()(
  persist(
    (set) => ({
      theme: DEFAULT_THEME,
      hasHydrated: false,
      toggleTheme: () => {
        set((state) => ({ theme: state.theme === THEME.DARK ? THEME.LIGHT : THEME.DARK }));
      },
      markHydrated: () => {
        set({ hasHydrated: true });
      },
    }),
    {
      name: STORAGE_KEY.THEME,
      storage: createRawStringStorage<PersistedTheme>({
        key: STORAGE_KEY.THEME,
        parse: parseTheme,
        serialize: (state) => state.theme,
      }),
      partialize: (state) => ({ theme: state.theme }),
      skipHydration: true,
      onRehydrateStorage: () => (state) => {
        state?.markHydrated();
      },
    },
  ),
);
