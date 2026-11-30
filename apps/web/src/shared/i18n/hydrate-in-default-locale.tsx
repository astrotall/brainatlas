'use client';

import type { ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { DEFAULT_LOCALE } from '@/shared/config';
import { useIsClient } from '@/shared/lib';
import { i18n } from './i18n';

const defaultLocaleI18n = i18n.cloneInstance({ lng: DEFAULT_LOCALE });

export interface HydrateInDefaultLocaleProps {
  children: ReactNode;
}

export const HydrateInDefaultLocale = ({ children }: HydrateInDefaultLocaleProps): ReactNode => {
  const isClient = useIsClient();
  return <I18nextProvider i18n={isClient ? i18n : defaultLocaleI18n}>{children}</I18nextProvider>;
};
