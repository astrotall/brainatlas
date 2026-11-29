import { act, fireEvent, render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ATLAS_EMBED_URL, DEFAULT_LOCALE, LOCALE, ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { ATLAS_CANVAS_ID, ATLAS_EMBED_TIMEOUT_MS } from '../config/home-content';
import { AtlasEmbed } from './atlas-embed';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'home');

const frame = (): HTMLIFrameElement | null =>
  screen.queryByTitle<HTMLIFrameElement>(t('hero.atlasFrameTitle'));

const renderEmbed = (): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <AtlasEmbed />
    </I18nextProvider>,
  );
};

const loadAtlas = (element: HTMLIFrameElement): void => {
  const atlas = document.implementation.createHTMLDocument();
  const canvas = atlas.createElement('canvas');
  canvas.id = ATLAS_CANVAS_ID;
  atlas.body.append(canvas);
  vi.spyOn(element, 'contentDocument', 'get').mockReturnValue(atlas);
  fireEvent.load(element);
};

describe('AtlasEmbed', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(async () => {
    vi.useRealTimers();
    await i18n.changeLanguage(DEFAULT_LOCALE);
  });

  it('frames the atlas in embed mode with no backdrop, and links to the full atlas', () => {
    renderEmbed();

    expect(frame()).toHaveAttribute('src', ATLAS_EMBED_URL);
    expect(frame()).toHaveAttribute('allow', 'fullscreen');
    expect(frame()).toHaveAttribute('loading', 'lazy');
    expect(frame()).toHaveClass('scheme-normal', 'bg-transparent');
    expect(screen.queryByAltText(t('hero.atlasPreviewAlt'))).toBeNull();
    expect(screen.getByRole('link', { name: t('hero.openFullAtlas') })).toHaveAttribute(
      'href',
      ROUTE.ATLAS,
    );
  });

  it('keeps the frame once the atlas has loaded, even after the timeout', () => {
    renderEmbed();
    const element = frame();
    if (element !== null) {
      loadAtlas(element);
    }

    act(() => {
      vi.advanceTimersByTime(ATLAS_EMBED_TIMEOUT_MS * 2);
    });

    expect(frame()).not.toBeNull();
  });

  it('falls back to the preview when the frame loads something other than the atlas', () => {
    renderEmbed();
    const element = frame();
    if (element !== null) {
      fireEvent.load(element);
    }

    expect(frame()).toBeNull();
    expect(screen.getByAltText(t('hero.atlasPreviewAlt'))).toBeInTheDocument();
  });

  it('falls back to the preview when the frame is blocked', () => {
    renderEmbed();
    const element = frame();
    if (element !== null) {
      vi.spyOn(element, 'contentDocument', 'get').mockReturnValue(null);
      fireEvent.load(element);
    }

    expect(frame()).toBeNull();
    expect(screen.getByAltText(t('hero.atlasPreviewAlt'))).toBeInTheDocument();
  });

  it('falls back to the preview when the atlas never loads', () => {
    renderEmbed();

    act(() => {
      vi.advanceTimersByTime(ATLAS_EMBED_TIMEOUT_MS - 1);
    });
    expect(frame()).not.toBeNull();

    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(frame()).toBeNull();
  });

  it('reloads the atlas in the new language when the visitor switches', async () => {
    renderEmbed();
    const before = frame();

    await act(async () => {
      await i18n.changeLanguage(LOCALE.EN);
    });

    const after = screen.queryByTitle(i18n.getFixedT(LOCALE.EN, 'home')('hero.atlasFrameTitle'));
    expect(after).not.toBeNull();
    expect(after).not.toBe(before);
  });
});

type IntersectionCallback = (entries: Array<{ isIntersecting: boolean }>) => void;

describe('AtlasEmbed below the fold', () => {
  let reveal: (() => void) | null = null;

  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal(
      'IntersectionObserver',
      class {
        constructor(callback: IntersectionCallback) {
          reveal = () => {
            callback([{ isIntersecting: true }]);
          };
        }

        observe(): void {
          return undefined;
        }

        disconnect(): void {
          return undefined;
        }
      },
    );
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    reveal = null;
  });

  it('does not give up on a lazy frame that has not been scrolled into view', () => {
    renderEmbed();

    act(() => {
      vi.advanceTimersByTime(ATLAS_EMBED_TIMEOUT_MS * 3);
    });

    expect(frame()).not.toBeNull();
  });

  it('starts the timeout once the frame comes into view', () => {
    renderEmbed();
    act(() => {
      vi.advanceTimersByTime(ATLAS_EMBED_TIMEOUT_MS * 3);
      reveal?.();
    });
    expect(frame()).not.toBeNull();

    act(() => {
      vi.advanceTimersByTime(ATLAS_EMBED_TIMEOUT_MS);
    });

    expect(frame()).toBeNull();
    expect(screen.getByAltText(t('hero.atlasPreviewAlt'))).toBeInTheDocument();
  });
});
