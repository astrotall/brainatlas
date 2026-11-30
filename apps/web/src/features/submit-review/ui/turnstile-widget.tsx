'use client';

import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { onceVisible } from '@/shared/lib';
import { loadTurnstile } from '../lib/turnstile-script';

const AUTO_THEME = 'auto';
const LOAD_AHEAD_MARGIN = '200px';

export interface TurnstileWidgetProps {
  siteKey: string;
  language: string;
  failedLabel: string;
  onToken: (token: string | null) => void;
}

export const TurnstileWidget = ({
  siteKey,
  language,
  failedLabel,
  onToken,
}: TurnstileWidgetProps): ReactNode => {
  const containerRef = useRef<HTMLDivElement>(null);
  const onTokenRef = useRef(onToken);
  const [isFailed, setIsFailed] = useState(false);

  useEffect(() => {
    onTokenRef.current = onToken;
  });

  useEffect(() => {
    let isActive = true;
    let remove: (() => void) | null = null;
    const forget = (): void => {
      onTokenRef.current(null);
    };

    const load = (): void => {
      void loadTurnstile()
        .then((api) => {
          const container = containerRef.current;
          if (!isActive || container === null) {
            return;
          }
          const widgetId = api.render(container, {
            sitekey: siteKey,
            language,
            theme: AUTO_THEME,
            callback: (token) => {
              onTokenRef.current(token);
            },
            'expired-callback': forget,
            'error-callback': forget,
          });
          if (typeof widgetId === 'string') {
            remove = () => {
              api.remove(widgetId);
            };
          }
        })
        .catch(() => {
          if (isActive) {
            setIsFailed(true);
          }
        });
    };
    const container = containerRef.current;
    const stopWaiting = container === null ? null : onceVisible(container, load, LOAD_AHEAD_MARGIN);

    return () => {
      isActive = false;
      stopWaiting?.();
      remove?.();
      forget();
    };
  }, [siteKey, language]);

  return isFailed ? (
    <p role="alert" className="m-0 text-small font-semibold text-brand-red">
      {failedLabel}
    </p>
  ) : (
    <div ref={containerRef} className="min-h-16.5" />
  );
};
