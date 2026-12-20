import { TURNSTILE_SCRIPT_URL } from '@/shared/config';

export interface TurnstileRenderOptions {
  sitekey: string;
  language: string;
  theme: 'auto';
  callback: (token: string) => void;
  'expired-callback': () => void;
  'error-callback': () => void;
}

export interface TurnstileApi {
  render: (container: HTMLElement, options: TurnstileRenderOptions) => string | null | undefined;
  remove: (widgetId: string) => void;
}

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

let pending: Promise<TurnstileApi> | null = null;

const injectScript = (): Promise<TurnstileApi> =>
  new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = TURNSTILE_SCRIPT_URL;
    script.async = true;
    script.addEventListener('load', () => {
      const api = window.turnstile;
      if (api === undefined) {
        reject(new Error('turnstile-missing'));
        return;
      }
      resolve(api);
    });
    script.addEventListener('error', () => {
      script.remove();
      reject(new Error('turnstile-blocked'));
    });
    document.head.append(script);
  });

export const loadTurnstile = (): Promise<TurnstileApi> => {
  const ready = window.turnstile;
  if (ready !== undefined) {
    return Promise.resolve(ready);
  }
  pending ??= injectScript().catch((error: unknown) => {
    pending = null;
    throw error;
  });
  return pending;
};
