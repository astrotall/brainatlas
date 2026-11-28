import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { DEFAULT_LOCALE, LOCALE, STORAGE_KEY } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { useLanguageStore } from '../model/language-store';
import { useLanguageSync } from '../model/use-language-sync';
import { LanguageSwitch } from './language-switch';

const SyncedSwitch = (): ReactNode => {
  useLanguageSync();
  return <LanguageSwitch />;
};

const renderSwitch = (): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <SyncedSwitch />
    </I18nextProvider>,
  );
};

beforeEach(() => {
  useLanguageStore.setState({ locale: DEFAULT_LOCALE, hasHydrated: false });
});

afterEach(async () => {
  await i18n.changeLanguage(DEFAULT_LOCALE);
});

describe('LanguageSwitch', () => {
  it('starts in Russian for a first-time visitor', () => {
    renderSwitch();

    expect(document.documentElement.lang).toBe(LOCALE.RU);
    expect(screen.getByRole('button', { name: 'Русский' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('restores English saved under conn_lang by the legacy pages', () => {
    window.localStorage.setItem(STORAGE_KEY.LANGUAGE, LOCALE.EN);

    renderSwitch();

    expect(document.documentElement.lang).toBe(LOCALE.EN);
    expect(i18n.language).toBe(LOCALE.EN);
    expect(screen.getByRole('group', { name: 'Language' })).toBeInTheDocument();
  });

  it('switches the language and stores it as a plain string', async () => {
    renderSwitch();

    await userEvent.click(screen.getByRole('button', { name: 'English' }));

    expect(window.localStorage.getItem(STORAGE_KEY.LANGUAGE)).toBe(LOCALE.EN);
    expect(document.documentElement.lang).toBe(LOCALE.EN);
    expect(screen.getByRole('button', { name: 'English' })).toHaveAttribute('aria-pressed', 'true');
  });

  it.each(['de', 'EN', '', 'en-GB'])('falls back to Russian for the stored value %j', (value) => {
    window.localStorage.setItem(STORAGE_KEY.LANGUAGE, value);

    renderSwitch();

    expect(document.documentElement.lang).toBe(LOCALE.RU);
  });
});
