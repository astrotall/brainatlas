import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DARK_THEME_CLASS, DEFAULT_THEME, STORAGE_KEY, THEME } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { useThemeStore } from '../model/theme-store';
import { useThemeSync } from '../model/use-theme-sync';
import { ThemeToggle } from './theme-toggle';

const SyncedToggle = (): ReactNode => {
  useThemeSync();
  return <ThemeToggle />;
};

const renderToggle = (node: ReactNode): void => {
  render(<I18nextProvider i18n={i18n}>{node}</I18nextProvider>);
};

const isDark = (): boolean => document.documentElement.classList.contains(DARK_THEME_CLASS);

beforeEach(() => {
  useThemeStore.setState({ theme: DEFAULT_THEME, hasHydrated: false });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('ThemeToggle', () => {
  it('stays invisible until the stored theme is known', () => {
    renderToggle(<ThemeToggle />);

    expect(screen.getByRole('button')).toHaveClass('invisible');
  });

  it('starts light for a first-time visitor', () => {
    renderToggle(<SyncedToggle />);

    expect(isDark()).toBe(false);
    expect(screen.getByRole('button')).not.toHaveClass('invisible');
  });

  it('restores a dark theme saved by the legacy pages', () => {
    window.localStorage.setItem(STORAGE_KEY.THEME, THEME.DARK);
    document.documentElement.classList.add(DARK_THEME_CLASS);

    renderToggle(<SyncedToggle />);

    expect(isDark()).toBe(true);
    expect(screen.getByRole('button')).toHaveAccessibleName(i18n.t('theme.toLight'));
  });

  it('switches the theme and stores it as a plain string', async () => {
    renderToggle(<SyncedToggle />);

    await userEvent.click(screen.getByRole('button'));
    expect(isDark()).toBe(true);
    expect(window.localStorage.getItem(STORAGE_KEY.THEME)).toBe(THEME.DARK);

    await userEvent.click(screen.getByRole('button'));
    expect(isDark()).toBe(false);
    expect(window.localStorage.getItem(STORAGE_KEY.THEME)).toBe(THEME.LIGHT);
  });

  it.each(['DARK', 'blue', '', '{"state":{"theme":"dark"},"version":0}'])(
    'falls back to light for the stored value %j',
    (value) => {
      window.localStorage.setItem(STORAGE_KEY.THEME, value);

      renderToggle(<SyncedToggle />);

      expect(isDark()).toBe(false);
    },
  );

  it('keeps working when storage is unavailable', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('SecurityError');
    });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('QuotaExceededError');
    });

    renderToggle(<SyncedToggle />);
    await userEvent.click(screen.getByRole('button'));

    expect(isDark()).toBe(true);
  });

  it('keeps working when the browser blocks access to localStorage itself', async () => {
    vi.spyOn(window, 'localStorage', 'get').mockImplementation(() => {
      throw new Error('SecurityError');
    });

    renderToggle(<SyncedToggle />);
    await userEvent.click(screen.getByRole('button'));

    expect(isDark()).toBe(true);
    expect(screen.getByRole('button')).not.toHaveClass('invisible');
  });
});
