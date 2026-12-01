'use client';

import type { AnimationItem } from 'lottie-web';
import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import { REDUCED_MOTION_QUERY } from '@/shared/config';

export interface TeamAvatarProps {
  src: string;
}

const LOAD_AHEAD_MARGIN = '200px';
const STILL_FRAME = 0;

const prefersStill = (): boolean =>
  typeof window.matchMedia === 'function' && window.matchMedia(REDUCED_MOTION_QUERY).matches;

export const TeamAvatar = ({ src }: TeamAvatarProps): ReactNode => {
  const containerRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (container === null || typeof IntersectionObserver !== 'function') {
      return undefined;
    }
    let isActive = true;
    let isLoading = false;
    let isVisible = false;
    let animation: AnimationItem | null = null;
    const isStill = prefersStill();

    const load = async (): Promise<void> => {
      isLoading = true;
      const { default: lottie } = await import('lottie-web/build/player/lottie_light');
      if (!isActive) {
        return;
      }
      animation = lottie.loadAnimation({
        container,
        renderer: 'svg',
        loop: true,
        autoplay: !isStill && isVisible,
        path: src,
      });
      if (isStill) {
        animation.addEventListener('DOMLoaded', () => {
          animation?.goToAndStop(STILL_FRAME, true);
        });
      }
    };

    const observer = new IntersectionObserver(
      (entries) => {
        isVisible = entries.some((entry) => entry.isIntersecting);
        if (!isLoading && isVisible) {
          void load();
          return;
        }
        if (animation === null || isStill) {
          return;
        }
        if (isVisible) {
          animation.play();
        } else {
          animation.pause();
        }
      },
      { rootMargin: LOAD_AHEAD_MARGIN },
    );
    observer.observe(container);

    return () => {
      isActive = false;
      observer.disconnect();
      animation?.destroy();
    };
  }, [src]);

  return <span ref={containerRef} aria-hidden="true" className="mb-3.5 block h-18 w-18" />;
};
