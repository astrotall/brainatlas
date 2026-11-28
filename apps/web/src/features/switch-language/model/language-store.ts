import { z } from 'zod';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { DEFAULT_LOCALE, LOCALES, STORAGE_KEY } from '@/shared/config';
import type { Locale } from '@/shared/config';
import { createRawStringStorage } from '@/shared/lib';

const localeSchema = z.enum(LOCALES);

interface PersistedLanguage {
  locale: Locale;
}

interface LanguageState extends PersistedLanguage {
  hasHydrated: boolean;
  setLocale: (locale: Locale) => void;
  markHydrated: () => void;
}

const parseLanguage = (raw: string): PersistedLanguage => {
  const result = localeSchema.safeParse(raw);
  return { locale: result.success ? result.data : DEFAULT_LOCALE };
};

export const useLanguageStore = create<LanguageState>()(
  persist(
    (set) => ({
      locale: DEFAULT_LOCALE,
      hasHydrated: false,
      setLocale: (locale) => {
        set({ locale });
      },
      markHydrated: () => {
        set({ hasHydrated: true });
      },
    }),
    {
      name: STORAGE_KEY.LANGUAGE,
      storage: createRawStringStorage<PersistedLanguage>({
        key: STORAGE_KEY.LANGUAGE,
        parse: parseLanguage,
        serialize: (state) => state.locale,
      }),
      partialize: (state) => ({ locale: state.locale }),
      skipHydration: true,
      onRehydrateStorage: () => (state) => {
        state?.markHydrated();
      },
    },
  ),
);
