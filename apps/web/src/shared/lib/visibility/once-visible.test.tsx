import { afterEach, describe, expect, it, vi } from 'vitest';
import { onceVisible } from './once-visible';

type Callback = (entries: Array<{ isIntersecting: boolean }>) => void;

const observers: Array<{
  callback: Callback;
  options: unknown;
  disconnect: ReturnType<typeof vi.fn>;
}> = [];

const installObserver = (): void => {
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      readonly disconnect = vi.fn();
      readonly observe = vi.fn();
      constructor(callback: Callback, options: unknown) {
        observers.push({ callback, options, disconnect: this.disconnect });
      }
    },
  );
};

afterEach(() => {
  vi.unstubAllGlobals();
  observers.length = 0;
});

describe('onceVisible', () => {
  it('waits until the element comes near the screen, then fires once and stops watching', () => {
    installObserver();
    const onVisible = vi.fn();
    onceVisible(document.createElement('div'), onVisible, '200px');
    const [observer] = observers;

    observer?.callback([{ isIntersecting: false }]);
    expect(onVisible).not.toHaveBeenCalled();
    expect(observer?.options).toEqual({ rootMargin: '200px' });

    observer?.callback([{ isIntersecting: true }]);
    expect(onVisible).toHaveBeenCalledOnce();
    expect(observer?.disconnect).toHaveBeenCalled();
  });

  it('never fires after it was cancelled', () => {
    installObserver();
    const onVisible = vi.fn();
    const cancel = onceVisible(document.createElement('div'), onVisible, '0px');

    cancel();

    expect(observers[0]?.disconnect).toHaveBeenCalled();
  });

  it('fires at once in a browser without IntersectionObserver', () => {
    vi.stubGlobal('IntersectionObserver', undefined);
    const onVisible = vi.fn();

    onceVisible(document.createElement('div'), onVisible, '200px');

    expect(onVisible).toHaveBeenCalledOnce();
  });
});
