import type { ReactNode } from 'react';
import { SiteFooter } from '@/widgets/site-footer';
import { SiteHeader } from '@/widgets/site-header';
import { SECTION_ID, MAIN_CONTENT_ID } from '@/shared/config';
import { HomeHero } from './home-hero';
import { LazyAtlasSection, LazyKnowledgeMapSection, LazyTeamSection } from './lazy-home-sections';
import { LibrarySection } from './library-section';
import { ReviewsSection } from './reviews-section';
import { SessionAnnouncement } from './session-announcement';
import { SiteJsonLd } from './site-json-ld';

export const HomeScreen = (): ReactNode => (
  <div id={SECTION_ID.TOP} className="flex min-h-screen flex-col">
    <SiteJsonLd />
    <SiteHeader isHome />
    <main id={MAIN_CONTENT_ID} className="flex-1">
      <HomeHero />
      <SessionAnnouncement />
      <LazyKnowledgeMapSection />
      <LazyAtlasSection />
      <LibrarySection />
      <ReviewsSection />
      <LazyTeamSection />
    </main>
    <SiteFooter isHome />
  </div>
);
