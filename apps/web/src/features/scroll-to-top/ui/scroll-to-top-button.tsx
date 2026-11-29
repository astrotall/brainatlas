'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Icon, ICON } from '@/shared/ui';
import { SCROLL_TO_TOP_THRESHOLD_PX } from '../config/scroll-threshold';
import { scrollToTop } from '../lib/scroll-to-top';
import { useIsScrolledPast } from '../model/use-is-scrolled-past';

export const ScrollToTopButton = (): ReactNode => {
  const { t } = useTranslation('common');
  const isVisible = useIsScrolledPast(SCROLL_TO_TOP_THRESHOLD_PX);

  if (!isVisible) {
    return null;
  }

  return (
    <button
      type="button"
      aria-label={t('scrollToTop')}
      title={t('scrollToTop')}
      onClick={scrollToTop}
      className="fixed right-5 bottom-5 z-50 flex h-12 w-12 cursor-pointer items-center justify-center rounded-full border border-line bg-card text-ink hover:bg-accent hover:text-on-accent md:right-8 md:bottom-8"
    >
      <Icon name={ICON.ARROW_UP} className="h-5 w-5" />
    </button>
  );
};
