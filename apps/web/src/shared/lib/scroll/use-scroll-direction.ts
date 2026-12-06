'use client';

import { useSyncExternalStore } from 'react';

export const SCROLL_DIRECTION = {
  UP: 'up',
  DOWN: 'down',
} as const;

export type ScrollDirection = (typeof SCROLL_DIRECTION)[keyof typeof SCROLL_DIRECTION];

const MIN_STEP_PX = 8;
const listeners = new Set<() => void>();
let lastY = 0;
let direction: ScrollDirection = SCROLL_DIRECTION.UP;

const onScroll = (): void => {
  const y = window.scrollY;
  if (Math.abs(y - lastY) < MIN_STEP_PX) {
    return;
  }
  const next = y > lastY ? SCROLL_DIRECTION.DOWN : SCROLL_DIRECTION.UP;
  lastY = y;
  if (next !== direction) {
    direction = next;
    listeners.forEach((listener) => {
      listener();
    });
  }
};

const subscribe = (onChange: () => void): (() => void) => {
  if (listeners.size === 0) {
    lastY = window.scrollY;
    direction = SCROLL_DIRECTION.UP;
    window.addEventListener('scroll', onScroll, { passive: true });
  }
  listeners.add(onChange);
  return () => {
    listeners.delete(onChange);
    if (listeners.size === 0) {
      window.removeEventListener('scroll', onScroll);
    }
  };
};

export const useScrollDirection = (): ScrollDirection =>
  useSyncExternalStore(
    subscribe,
    () => direction,
    () => SCROLL_DIRECTION.UP,
  );
