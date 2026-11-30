import type { ReactNode } from 'react';
import { DEFAULT_LOCALE, PUBLIC_FILE, toPublicPath } from '@/shared/config';
import { manrope } from '../styles/fonts';
import { AppProviders } from './app-providers';
import '../styles/globals.css';

interface RootLayoutProps {
  children: ReactNode;
}

export const RootLayout = ({ children }: RootLayoutProps): ReactNode => (
  <html
    lang={DEFAULT_LOCALE}
    className={manrope.variable}
    data-scroll-behavior="smooth"
    suppressHydrationWarning
  >
    <head>
      <script src={toPublicPath(PUBLIC_FILE.THEME_INIT)} />
    </head>
    <body className="m-0 bg-page font-sans text-ink antialiased">
      <AppProviders>{children}</AppProviders>
    </body>
  </html>
);
