import { act, fireEvent, renderHook } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { SCROLL_DIRECTION, useScrollDirection } from './use-scroll-direction';

const scrollTo = (y: number): void => {
  act(() => {
    Object.defineProperty(window, 'scrollY', { value: y, configurable: true });
    fireEvent.scroll(window);
  });
};

afterEach(() => {
  scrollTo(0);
});

describe('useScrollDirection', () => {
  it('starts up, turns down on a scroll down and up again on a scroll up', () => {
    const { result } = renderHook(() => useScrollDirection());
    expect(result.current).toBe(SCROLL_DIRECTION.UP);

    scrollTo(300);
    expect(result.current).toBe(SCROLL_DIRECTION.DOWN);

    scrollTo(200);
    expect(result.current).toBe(SCROLL_DIRECTION.UP);
  });

  it('ignores a jitter of a few pixels', () => {
    const { result } = renderHook(() => useScrollDirection());

    scrollTo(300);
    scrollTo(296);

    expect(result.current).toBe(SCROLL_DIRECTION.DOWN);
  });

  it('starts up again for a new reader after the last one left', () => {
    const first = renderHook(() => useScrollDirection());
    scrollTo(500);
    expect(first.result.current).toBe(SCROLL_DIRECTION.DOWN);
    first.unmount();

    const second = renderHook(() => useScrollDirection());

    expect(second.result.current).toBe(SCROLL_DIRECTION.UP);
  });
});
