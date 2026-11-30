'use client';

import { lazy, Suspense } from 'react';
import type { ReactNode } from 'react';
import { SECTION_ID } from '@/shared/config';
import type { SectionId } from '@/shared/config';
import { HydrateInDefaultLocale } from '@/shared/i18n';

const KnowledgeMap = lazy(() =>
  import('./knowledge-map-section').then((module) => ({ default: module.KnowledgeMapSection })),
);

const Atlas = lazy(() =>
  import('./atlas-section').then((module) => ({ default: module.AtlasSection })),
);

const Team = lazy(() =>
  import('./team-section').then((module) => ({ default: module.TeamSection })),
);

interface PlaceholderProps {
  id: SectionId;
  heightClass: string;
}

const Placeholder = ({ id, heightClass }: PlaceholderProps): ReactNode => (
  <section id={id} aria-hidden="true" className={heightClass} />
);

export const LazyKnowledgeMapSection = (): ReactNode => (
  <Suspense fallback={<Placeholder id={SECTION_ID.COURSE} heightClass="min-h-240" />}>
    <HydrateInDefaultLocale>
      <KnowledgeMap />
    </HydrateInDefaultLocale>
  </Suspense>
);

export const LazyAtlasSection = (): ReactNode => (
  <Suspense fallback={<Placeholder id={SECTION_ID.ATLAS} heightClass="min-h-200" />}>
    <HydrateInDefaultLocale>
      <Atlas />
    </HydrateInDefaultLocale>
  </Suspense>
);

export const LazyTeamSection = (): ReactNode => (
  <Suspense fallback={<Placeholder id={SECTION_ID.TEAM} heightClass="min-h-120" />}>
    <HydrateInDefaultLocale>
      <Team />
    </HydrateInDefaultLocale>
  </Suspense>
);
