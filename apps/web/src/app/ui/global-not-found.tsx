import type { ReactNode } from 'react';
import { NotFoundScreen } from '@/screens/not-found';
import { DEFAULT_LOCALE } from '@/shared/config';
import { NotFoundLocale } from './not-found-locale';
import { RootLayout } from './root-layout';

export const GlobalNotFound = (): ReactNode => (
  <RootLayout locale={DEFAULT_LOCALE}>
    <NotFoundLocale>
      <NotFoundScreen />
    </NotFoundLocale>
  </RootLayout>
);
