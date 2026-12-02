'use client';

import '../config/home-translations';
import Image from 'next/image';
import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import {
  ATLAS_EMBED_URL,
  ATLAS_PREVIEW_SIZE,
  PUBLIC_FILE,
  ROUTE,
  toPublicPath,
} from '@/shared/config';
import { ATLAS_CANVAS_ID, ATLAS_EMBED_TIMEOUT_MS } from '../config/home-content';

const hasAtlas = (frame: HTMLIFrameElement): boolean => {
  try {
    return frame.contentDocument?.getElementById(ATLAS_CANVAS_ID) != null;
  } catch {
    return false;
  }
};

const FRAME_CLASS = 'absolute inset-0 h-full w-full border-0 bg-transparent scheme-normal';

export const AtlasEmbed = (): ReactNode => {
  const { t, i18n } = useTranslation('home');
  const frameRef = useRef<HTMLIFrameElement>(null);
  const [isFailed, setIsFailed] = useState(false);

  useEffect(() => {
    const frame = frameRef.current;
    if (frame === null) {
      return undefined;
    }
    let timer: number | undefined;
    const settle = (): void => {
      window.clearTimeout(timer);
      setIsFailed(!hasAtlas(frame));
    };
    const startTimeout = (): void => {
      if (timer === undefined && !hasAtlas(frame)) {
        timer = window.setTimeout(() => {
          setIsFailed(true);
        }, ATLAS_EMBED_TIMEOUT_MS);
      }
    };
    const observer =
      typeof IntersectionObserver === 'function'
        ? new IntersectionObserver((entries) => {
            if (entries.some((entry) => entry.isIntersecting)) {
              observer?.disconnect();
              startTimeout();
            }
          })
        : null;
    if (observer === null) {
      startTimeout();
    } else {
      observer.observe(frame);
    }
    frame.addEventListener('load', settle);
    return () => {
      window.clearTimeout(timer);
      observer?.disconnect();
      frame.removeEventListener('load', settle);
    };
  }, [i18n.language]);

  return (
    <figure className="relative m-0 aspect-atlas w-full">
      {isFailed ? (
        <Image
          priority
          src={toPublicPath(PUBLIC_FILE.ATLAS_PREVIEW)}
          width={ATLAS_PREVIEW_SIZE.width}
          height={ATLAS_PREVIEW_SIZE.height}
          alt={t('hero.atlasPreviewAlt')}
          className="absolute inset-0 h-full w-full rounded-panel object-cover"
        />
      ) : (
        <iframe
          key={i18n.language}
          ref={frameRef}
          src={ATLAS_EMBED_URL}
          title={t('hero.atlasFrameTitle')}
          allow="fullscreen"
          loading="lazy"
          className={FRAME_CLASS}
        />
      )}
      <a
        href={ROUTE.ATLAS}
        className="absolute right-4 bottom-4 flex min-h-11 items-center rounded-full bg-accent px-4 text-small font-bold text-on-accent transition-opacity hover:opacity-90"
      >
        {t('hero.openFullAtlas')}
      </a>
    </figure>
  );
};
