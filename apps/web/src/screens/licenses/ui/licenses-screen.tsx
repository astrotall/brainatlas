import type { ReactNode } from 'react';
import { SiteFooter } from '@/widgets/site-footer';
import { SiteHeader } from '@/widgets/site-header';
import { MAIN_CONTENT_ID } from '@/shared/config';
import { LicensesContent } from './licenses-content';

export const LicensesScreen = (): ReactNode => (
  <div className="flex min-h-screen flex-col">
    <SiteHeader />
    <main id={MAIN_CONTENT_ID} className="flex-1">
      <LicensesContent />
    </main>
    <SiteFooter />
  </div>
);
