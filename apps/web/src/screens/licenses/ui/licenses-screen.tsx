import type { ReactNode } from 'react';
import { SiteFooter } from '@/widgets/site-footer';
import { SiteHeader } from '@/widgets/site-header';
import { LicensesContent } from './licenses-content';

export const LicensesScreen = (): ReactNode => (
  <div className="flex min-h-screen flex-col">
    <SiteHeader />
    <main className="flex-1">
      <LicensesContent />
    </main>
    <SiteFooter />
  </div>
);
