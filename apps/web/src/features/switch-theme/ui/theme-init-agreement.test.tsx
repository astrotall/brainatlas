import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { render } from '@testing-library/react';
import type { ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  DARK_THEME_CLASS,
  DEFAULT_THEME,
  PUBLIC_DIRECTORY,
  PUBLIC_FILE,
  STORAGE_KEY,
  THEME,
  THEMES,
} from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { useThemeStore } from '../model/theme-store';
import { useThemeSync } from '../model/use-theme-sync';

const THEME_INIT = readFileSync(
  join(process.cwd(), PUBLIC_DIRECTORY, PUBLIC_FILE.THEME_INIT),
  'utf8',
);

const Synced = (): ReactNode => {
  useThemeSync();
  return null;
};

const isDark = (): boolean => document.documentElement.classList.contains(DARK_THEME_CLASS);

const renderSynced = (): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <Synced />
    </I18nextProvider>,
  );
};

beforeEach(() => {
  useThemeStore.setState({ theme: DEFAULT_THEME, hasHydrated: false });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('theme-init.js and the theme store agree', () => {
  it.each(['dark', 'light', 'DARK', ' dark', 'dark ', '', 'null', '{"state":{"theme":"dark"}}'])(
    'never flips the first-paint theme after hydration for the stored value %j',
    (value) => {
      window.localStorage.setItem(STORAGE_KEY.THEME, value);
      new Function(THEME_INIT)();
      const atFirstPaint = isDark();

      renderSynced();

      expect(isDark()).toBe(atFirstPaint);
      expect(THEMES).toContain(useThemeStore.getState().theme);
    },
  );

  it('never removes the dark class on the way to hydration, which would flash light', () => {
    window.localStorage.setItem(STORAGE_KEY.THEME, THEME.DARK);
    new Function(THEME_INIT)();
    const toggle = vi.spyOn(document.documentElement.classList, 'toggle');

    renderSynced();

    expect(toggle).not.toHaveBeenCalledWith(DARK_THEME_CLASS, false);
    expect(isDark()).toBe(true);
  });
});
