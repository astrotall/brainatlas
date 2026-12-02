import type { AnimationItem } from 'lottie-web';
import { enqueueIdle, whenIdle } from './idle-queue';

export interface EmojiPlayerOptions {
  container: Element;
  src: string;
  isStill: boolean;
}

export interface EmojiPlayer {
  prepare: () => void;
  setVisible: (isVisible: boolean) => void;
  destroy: () => void;
}

const FIRST_FRAME = 0;
const WARM_UP_FRAMES_PER_SLICE = 6;

const whenBuilt = (animation: AnimationItem): Promise<boolean> =>
  new Promise((resolve) => {
    animation.addEventListener('DOMLoaded', () => {
      resolve(true);
    });
    ['data_failed' as const, 'destroy' as const].forEach((event) => {
      animation.addEventListener(event, () => {
        resolve(false);
      });
    });
  });

export const createEmojiPlayer = ({ container, src, isStill }: EmojiPlayerOptions): EmojiPlayer => {
  let animation: AnimationItem | null = null;
  let isRequested = false;
  let isDestroyed = false;
  let isBuilt = false;
  let isVisible = false;
  let hasStarted = false;

  const sync = (): void => {
    if (animation === null || !isBuilt || isStill) {
      return;
    }
    if (!isVisible) {
      animation.pause();
    } else if (hasStarted) {
      animation.play();
    } else {
      hasStarted = true;
      animation.goToAndPlay(FIRST_FRAME, true);
    }
  };

  const canWarmUp = (): boolean => !isDestroyed && !hasStarted;

  const warmUp = async (): Promise<void> => {
    for (
      let start = FIRST_FRAME;
      animation !== null && canWarmUp() && start < animation.totalFrames;
      start += WARM_UP_FRAMES_PER_SLICE
    ) {
      const end = Math.min(start + WARM_UP_FRAMES_PER_SLICE, animation.totalFrames);
      for (let frame = start; frame < end; frame += 1) {
        animation.goToAndStop(frame, true);
      }
      await whenIdle();
    }
    if (canWarmUp()) {
      animation?.goToAndStop(FIRST_FRAME, true);
    }
  };

  const build = async (): Promise<void> => {
    if (isDestroyed) {
      return;
    }
    const { default: lottie } = await import('lottie-web/build/player/lottie_light');
    if (isDestroyed) {
      return;
    }
    animation = lottie.loadAnimation({
      container,
      renderer: 'svg',
      loop: true,
      autoplay: false,
      path: src,
    });
    isBuilt = await whenBuilt(animation);
    sync();
    if (isBuilt && !isStill) {
      void enqueueIdle(warmUp);
    }
  };

  return {
    prepare: () => {
      if (!isRequested) {
        isRequested = true;
        void enqueueIdle(build);
      }
    },
    setVisible: (value) => {
      isVisible = value;
      sync();
    },
    destroy: () => {
      isDestroyed = true;
      animation?.destroy();
      animation = null;
    },
  };
};
