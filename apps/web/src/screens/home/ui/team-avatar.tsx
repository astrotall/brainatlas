'use client';

import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import { REDUCED_MOTION_QUERY } from '@/shared/config';
import { onceVisible } from '@/shared/lib';
import { createEmojiPlayer } from '../lib/emoji-player';

export interface TeamAvatarProps {
  src: string;
}

const PREPARE_AHEAD_MARGIN = '150% 0px';

const prefersStill = (): boolean =>
  typeof window.matchMedia === 'function' && window.matchMedia(REDUCED_MOTION_QUERY).matches;

export const TeamAvatar = ({ src }: TeamAvatarProps): ReactNode => {
  const containerRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (container === null || typeof IntersectionObserver !== 'function') {
      return undefined;
    }
    const player = createEmojiPlayer({ container, src, isStill: prefersStill() });
    const stopWaiting = onceVisible(container, player.prepare, PREPARE_AHEAD_MARGIN);
    const observer = new IntersectionObserver((entries) => {
      player.setVisible(entries.at(-1)?.isIntersecting ?? false);
    });
    observer.observe(container);

    return () => {
      stopWaiting();
      observer.disconnect();
      player.destroy();
    };
  }, [src]);

  return <span ref={containerRef} aria-hidden="true" className="mb-3.5 block h-18 w-18" />;
};
