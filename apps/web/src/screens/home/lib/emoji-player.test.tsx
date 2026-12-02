import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createEmojiPlayer } from './emoji-player';
import type { EmojiPlayer } from './emoji-player';

const TOTAL_FRAMES = 20;

class FakeAnimation {
  readonly totalFrames = TOTAL_FRAMES;
  readonly play = vi.fn();
  readonly pause = vi.fn();
  readonly goToAndPlay = vi.fn();
  readonly goToAndStop = vi.fn();
  private readonly listeners = new Map<string, () => void>();

  addEventListener(event: string, listener: () => void): void {
    this.listeners.set(event, listener);
  }

  emit(event: string): void {
    this.listeners.get(event)?.();
  }

  destroy(): void {
    this.emit('destroy');
  }
}

const { loadAnimation } = vi.hoisted(() => ({ loadAnimation: vi.fn() }));

vi.mock('lottie-web/build/player/lottie_light', () => ({ default: { loadAnimation } }));

let animations: FakeAnimation[] = [];
let players: EmojiPlayer[] = [];

const create = (isStill = false): EmojiPlayer => {
  const player = createEmojiPlayer({
    container: document.createElement('span'),
    src: '/emoji.json',
    isStill,
  });
  players.push(player);
  return player;
};

const animationAt = async (index: number): Promise<FakeAnimation> => {
  await vi.waitFor(() => {
    expect(animations.length).toBeGreaterThan(index);
  });
  const animation = animations[index];
  if (animation === undefined) {
    throw new Error('animation was not created');
  }
  return animation;
};

const settle = (): Promise<void> =>
  new Promise((resolve) => {
    setTimeout(resolve, 150);
  });

beforeEach(() => {
  animations = [];
  players = [];
  loadAnimation.mockReset().mockImplementation(() => {
    const animation = new FakeAnimation();
    animations.push(animation);
    return animation;
  });
});

afterEach(async () => {
  players.forEach((player) => {
    player.destroy();
  });
  await settle();
});

describe('createEmojiPlayer', () => {
  it('builds once and walks every frame off screen without playing', async () => {
    const player = create();
    player.prepare();
    player.prepare();
    const animation = await animationAt(0);
    animation.emit('DOMLoaded');

    await vi.waitFor(() => {
      expect(animation.goToAndStop).toHaveBeenCalledTimes(TOTAL_FRAMES + 1);
    });
    expect(animation.goToAndStop).toHaveBeenLastCalledWith(0, true);
    expect(animation.goToAndPlay).not.toHaveBeenCalled();
    expect(loadAnimation).toHaveBeenCalledOnce();
    expect(loadAnimation).toHaveBeenCalledWith(expect.objectContaining({ autoplay: false }));
  });

  it('starts from the first frame on screen, then pauses and resumes', async () => {
    const player = create();
    player.prepare();
    const animation = await animationAt(0);
    animation.emit('DOMLoaded');
    await settle();

    player.setVisible(true);
    expect(animation.goToAndPlay).toHaveBeenCalledExactlyOnceWith(0, true);
    player.setVisible(false);
    expect(animation.pause).toHaveBeenCalled();
    player.setVisible(true);
    expect(animation.play).toHaveBeenCalledOnce();
    expect(animation.goToAndPlay).toHaveBeenCalledOnce();
  });

  it('plays at once and skips the warm-up when it is on screen before it is built', async () => {
    const player = create();
    player.prepare();
    player.setVisible(true);
    const animation = await animationAt(0);
    animation.emit('DOMLoaded');

    await vi.waitFor(() => {
      expect(animation.goToAndPlay).toHaveBeenCalledOnce();
    });
    await settle();
    expect(animation.goToAndStop).not.toHaveBeenCalled();
  });

  it('never moves under reduced motion', async () => {
    const player = create(true);
    player.prepare();
    player.setVisible(true);
    const animation = await animationAt(0);
    animation.emit('DOMLoaded');
    await settle();

    expect(animation.goToAndPlay).not.toHaveBeenCalled();
    expect(animation.play).not.toHaveBeenCalled();
    expect(animation.goToAndStop).not.toHaveBeenCalled();
  });

  it('builds the next emoji only after the previous one', async () => {
    create().prepare();
    create().prepare();
    const first = await animationAt(0);
    await settle();
    expect(animations).toHaveLength(1);

    first.emit('DOMLoaded');
    expect(await animationAt(1)).not.toBe(first);
  });

  it.each(['data_failed', 'destroy'])('lets the next emoji through after %s', async (event) => {
    create().prepare();
    create().prepare();
    const first = await animationAt(0);

    first.emit(event);

    await animationAt(1);
    expect(first.goToAndPlay).not.toHaveBeenCalled();
  });

  it('builds nothing when it is removed before its turn', async () => {
    const player = create();
    player.prepare();
    player.destroy();
    await settle();

    expect(loadAnimation).not.toHaveBeenCalled();
  });
});
