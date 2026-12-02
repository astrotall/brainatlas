const IDLE_TIMEOUT_MS = 200;
const IDLE_FALLBACK_MS = 16;

export const whenIdle = (): Promise<void> =>
  new Promise((resolve) => {
    const finish = (): void => {
      resolve();
    };
    if (typeof window.requestIdleCallback === 'function') {
      window.requestIdleCallback(finish, { timeout: IDLE_TIMEOUT_MS });
      return;
    }
    window.setTimeout(finish, IDLE_FALLBACK_MS);
  });

let tail: Promise<void> = Promise.resolve();

export const enqueueIdle = (task: () => Promise<void>): Promise<void> => {
  tail = tail
    .then(whenIdle)
    .then(task)
    .catch(() => undefined);
  return tail;
};
