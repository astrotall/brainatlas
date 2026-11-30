import type { ReactNode } from 'react';
import { LOCALE } from '@/shared/config';
import { RootLayout } from './root-layout';

export interface LocaleRootLayoutProps {
  children: ReactNode;
}

export const RussianRootLayout = ({ children }: LocaleRootLayoutProps): ReactNode => (
  <RootLayout locale={LOCALE.RU}>{children}</RootLayout>
);
