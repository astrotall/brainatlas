import { act, render } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { TurnstileWidget } from './turnstile-widget';

type Callback = (entries: Array<{ isIntersecting: boolean }>) => void;

let reveal: Callback | null = null;
const renderWidget = vi.fn<() => string>(() => 'widget-1');

beforeEach(() => {
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      readonly observe = vi.fn();
      readonly disconnect = vi.fn();
      constructor(callback: Callback) {
        reveal = callback;
      }
    },
  );
  window.turnstile = { render: renderWidget, remove: vi.fn() };
});

afterEach(() => {
  vi.unstubAllGlobals();
  delete window.turnstile;
  renderWidget.mockClear();
  reveal = null;
});

describe('TurnstileWidget', () => {
  it('loads Cloudflare only once the form comes near the screen', async () => {
    render(
      <TurnstileWidget
        siteKey="1x00000000000000000000AA"
        language="ru"
        failedLabel="x"
        onToken={vi.fn()}
      />,
    );

    expect(renderWidget).not.toHaveBeenCalled();

    await act(async () => {
      reveal?.([{ isIntersecting: true }]);
      await Promise.resolve();
    });

    expect(renderWidget).toHaveBeenCalledOnce();
  });

  it('never loads it for a form that left before it was seen', () => {
    const { unmount } = render(
      <TurnstileWidget
        siteKey="1x00000000000000000000AA"
        language="ru"
        failedLabel="x"
        onToken={vi.fn()}
      />,
    );

    unmount();
    reveal?.([{ isIntersecting: true }]);

    expect(renderWidget).not.toHaveBeenCalled();
  });
});
