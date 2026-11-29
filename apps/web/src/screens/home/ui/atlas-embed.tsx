'use client';

import Image from 'next/image';
import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { ATLAS_EMBED_URL, PUBLIC_FILE, ROUTE, toPublicPath } from '@/shared/config';
import {
  ATLAS_CANVAS_ID,
  ATLAS_EMBED_TIMEOUT_MS,
  ATLAS_PREVIEW_SIZE,
} from '../config/home-content';

const hasAtlas = (frame: HTMLIFrameElement): boolean => {
  try {
    return frame.contentDocument?.getElementById(ATLAS_CANVAS_ID) != null;
  } catch {
    return false;
  }
};

const FRAME_CLASS = 'absolute inset-0 h-full w-full border-0 bg-transparent';

export const AtlasEmbed = (): ReactNode => {
  const { t, i18n } = useTranslation('home');
  const frameRef = useRef<HTMLIFrameElement>(null);
  const [isFailed, setIsFailed] = useState(false);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setIsFailed(true);
    }, ATLAS_EMBED_TIMEOUT_MS);
    const frame = frameRef.current;
    const onLoad = (): void => {
      window.clearTimeout(timer);
      setIsFailed(frame === null || !hasAtlas(frame));
    };
    if (frame !== null && hasAtlas(frame)) {
      window.clearTimeout(timer);
    }
    frame?.addEventListener('load', onLoad);
    return () => {
      window.clearTimeout(timer);
      frame?.removeEventListener('load', onLoad);
    };
  }, [i18n.language]);

  return (
    <figure className="relative m-0 aspect-atlas w-full overflow-hidden rounded-panel border border-line bg-atlas">
      <Image
        priority
        src={toPublicPath(PUBLIC_FILE.ATLAS_PREVIEW)}
        width={ATLAS_PREVIEW_SIZE.width}
        height={ATLAS_PREVIEW_SIZE.height}
        alt={t('hero.atlasPreviewAlt')}
        className="absolute inset-0 h-full w-full object-cover"
      />
      {isFailed ? null : (
        <iframe
          key={i18n.language}
          ref={frameRef}
          src={ATLAS_EMBED_URL}
          title={t('hero.atlasFrameTitle')}
          allow="fullscreen"
          className={FRAME_CLASS}
        />
      )}
      <a
        href={ROUTE.ATLAS}
        className="absolute right-4 bottom-4 rounded-full bg-card px-4 py-2 text-small font-bold text-ink"
      >
        {t('hero.openFullAtlas')}
      </a>
    </figure>
  );
};
