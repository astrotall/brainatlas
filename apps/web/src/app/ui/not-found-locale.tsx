'use client';

import { useEffect } from 'react';
import type { ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { DEFAULT_LOCALE, splitLocalePath } from '@/shared/config';
import { i18nFor } from '@/shared/i18n';
import { useIsClient } from '@/shared/lib';

export interface NotFoundLocaleProps {
  children: ReactNode;
}

export const NotFoundLocale = ({ children }: NotFoundLocaleProps): ReactNode => {
  const isClient = useIsClient();
  const locale = isClient ? splitLocalePath(window.location.pathname).locale : DEFAULT_LOCALE;

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  return <I18nextProvider i18n={i18nFor(locale)}>{children}</I18nextProvider>;
};
