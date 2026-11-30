import type { ReactNode } from 'react';
import { PUBLIC_FILE, toPublicPath } from '@/shared/config';
import type { Locale } from '@/shared/config';
import { manrope } from '../styles/fonts';
import { AppProviders } from './app-providers';
import '../styles/globals.css';

export interface RootLayoutProps {
  children: ReactNode;
  locale: Locale;
}

export const RootLayout = ({ children, locale }: RootLayoutProps): ReactNode => (
  <html
    lang={locale}
    className={manrope.variable}
    data-scroll-behavior="smooth"
    suppressHydrationWarning
  >
    <head>
      <script src={toPublicPath(PUBLIC_FILE.LOCALE_INIT)} />
      <script src={toPublicPath(PUBLIC_FILE.THEME_INIT)} />
    </head>
    <body className="m-0 bg-page font-sans text-ink antialiased">
      <AppProviders locale={locale}>{children}</AppProviders>
    </body>
  </html>
);
