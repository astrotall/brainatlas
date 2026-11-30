import type { ReactNode } from 'react';
import { LOCALE } from '@/shared/config';
import { RootLayout } from './root-layout';
import type { LocaleRootLayoutProps } from './russian-root-layout';

export const EnglishRootLayout = ({ children }: LocaleRootLayoutProps): ReactNode => (
  <RootLayout locale={LOCALE.EN}>{children}</RootLayout>
);
