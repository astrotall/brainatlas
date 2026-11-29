import { act, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { i18n } from '@/shared/i18n';
import { SCROLL_TO_TOP_THRESHOLD_PX } from '../config/scroll-threshold';
import { ScrollToTopButton } from './scroll-to-top-button';

const scrollTo = vi.fn();

const scrollPageTo = (y: number): void => {
  act(() => {
    Object.defineProperty(window, 'scrollY', { value: y, configurable: true });
    fireEvent.scroll(window);
  });
};

const matchMediaReturning = (matches: boolean): void => {
  vi.stubGlobal(
    'matchMedia',
    vi.fn(() => ({ matches })),
  );
};

const renderButton = (): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <ScrollToTopButton />
    </I18nextProvider>,
  );
};

const button = (): HTMLElement | null =>
  screen.queryByRole('button', { name: i18n.t('scrollToTop') });

beforeEach(() => {
  vi.stubGlobal('scrollTo', scrollTo);
  scrollPageTo(0);
});

afterEach(() => {
  vi.unstubAllGlobals();
  scrollTo.mockReset();
});

describe('ScrollToTopButton', () => {
  it('stays hidden at the top and exactly at the threshold', () => {
    renderButton();
    expect(button()).toBeNull();

    scrollPageTo(SCROLL_TO_TOP_THRESHOLD_PX);
    expect(button()).toBeNull();
  });

  it('appears past the threshold and hides again on the way back up', () => {
    renderButton();

    scrollPageTo(SCROLL_TO_TOP_THRESHOLD_PX + 1);
    expect(button()).toBeInTheDocument();

    scrollPageTo(10);
    expect(button()).toBeNull();
  });

  it('scrolls smoothly to the top', async () => {
    matchMediaReturning(false);
    renderButton();
    scrollPageTo(SCROLL_TO_TOP_THRESHOLD_PX * 3);

    const target = button();
    expect(target).not.toBeNull();
    if (target !== null) {
      await userEvent.click(target);
    }

    expect(scrollTo).toHaveBeenCalledExactlyOnceWith({ top: 0, behavior: 'smooth' });
  });

  it('jumps without animation when the visitor prefers reduced motion', () => {
    matchMediaReturning(true);
    renderButton();
    scrollPageTo(SCROLL_TO_TOP_THRESHOLD_PX * 3);

    const target = button();
    if (target !== null) {
      fireEvent.click(target);
    }

    expect(scrollTo).toHaveBeenCalledExactlyOnceWith({ top: 0, behavior: 'auto' });
  });

  it('still scrolls in a browser without matchMedia', () => {
    vi.stubGlobal('matchMedia', undefined);
    renderButton();
    scrollPageTo(SCROLL_TO_TOP_THRESHOLD_PX * 3);

    const target = button();
    if (target !== null) {
      fireEvent.click(target);
    }

    expect(scrollTo).toHaveBeenCalledExactlyOnceWith({ top: 0, behavior: 'smooth' });
  });
});
