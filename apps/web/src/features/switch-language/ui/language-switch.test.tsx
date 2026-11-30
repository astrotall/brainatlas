import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LOCALE, STORAGE_KEY } from '@/shared/config';
import type { Locale } from '@/shared/config';
import { i18nFor } from '@/shared/i18n';
import { LanguageSwitch } from './language-switch';

const assign = vi.fn();

const renderSwitch = (locale: Locale): void => {
  render(
    <I18nextProvider i18n={i18nFor(locale)}>
      <LanguageSwitch />
    </I18nextProvider>,
  );
};

beforeEach(() => {
  vi.stubGlobal('location', { pathname: '/workbook', search: '', hash: '#notes', assign });
});

afterEach(() => {
  vi.unstubAllGlobals();
  assign.mockReset();
  window.localStorage.clear();
});

describe('LanguageSwitch', () => {
  it('marks the language of the page it is on', () => {
    renderSwitch(LOCALE.EN);

    expect(screen.getByRole('button', { name: 'English' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Русский' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
  });

  it('opens the same page in the other language and remembers the choice', async () => {
    renderSwitch(LOCALE.RU);

    await userEvent.click(screen.getByRole('button', { name: 'English' }));

    expect(assign).toHaveBeenCalledWith('/en/workbook#notes');
    expect(window.localStorage.getItem(STORAGE_KEY.LANGUAGE)).toBe(LOCALE.EN);
  });

  it('does nothing when the current language is pressed again', async () => {
    renderSwitch(LOCALE.RU);

    await userEvent.click(screen.getByRole('button', { name: 'Русский' }));

    expect(assign).not.toHaveBeenCalled();
  });
});
