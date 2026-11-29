import type { ReactNode } from 'react';
import { SiteFooter } from '@/widgets/site-footer';
import { SiteHeader } from '@/widgets/site-header';
import { SECTION_ID } from '@/shared/config';
import { AtlasSection } from './atlas-section';
import { HomeHero } from './home-hero';
import { KnowledgeMapSection } from './knowledge-map-section';
import { LibrarySection } from './library-section';
import { ReviewsSection } from './reviews-section';

export const HomeScreen = (): ReactNode => (
  <div id={SECTION_ID.TOP} className="flex min-h-screen flex-col">
    <SiteHeader isHome />
    <main className="flex-1">
      <HomeHero />
      <KnowledgeMapSection />
      <AtlasSection />
      <LibrarySection />
      <ReviewsSection />
    </main>
    <SiteFooter isHome />
  </div>
);
