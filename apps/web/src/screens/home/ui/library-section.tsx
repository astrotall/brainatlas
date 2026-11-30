'use client';

import { lazy, Suspense } from 'react';
import type { ReactNode } from 'react';
import { SECTION_ID } from '@/shared/config';
import { HydrateInDefaultLocale } from '@/shared/i18n';
import { Section } from '@/shared/ui';

const LibraryBody = lazy(() =>
  import('./library-body').then((module) => ({ default: module.LibraryBody })),
);

const LibraryFallback = (): ReactNode => (
  <div aria-hidden="true" className="min-h-200 rounded-panel border border-line bg-card" />
);

export const LibrarySection = (): ReactNode => (
  <Section id={SECTION_ID.RESOURCES}>
    <Suspense fallback={<LibraryFallback />}>
      <HydrateInDefaultLocale>
        <LibraryBody />
      </HydrateInDefaultLocale>
    </Suspense>
  </Section>
);
