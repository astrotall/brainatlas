import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { SiteFooter } from '../../src/widgets/site-footer';
import { SiteHeader } from '../../src/widgets/site-header';
import { ContentSection } from './content-section';
import { ControlsSection } from './controls-section';
import { DomainSection } from './domain-section';
import { ShowcaseSection } from './showcase-section';
import { TokensSection } from './tokens-section';

const meta = {
  title: 'Showcase',
  parameters: { layout: 'fullscreen' },
} satisfies Meta;

export default meta;

type Story = StoryObj<typeof meta>;

export const AllComponents: Story = {
  render: () => (
    <div id="showcase" className="flex flex-col">
      <SiteHeader isHome />
      <TokensSection />
      <ControlsSection />
      <ContentSection />
      <DomainSection />
      <ShowcaseSection title="widgets · SiteFooter">
        <span className="text-small text-muted">SiteHeader is at the top of this page.</span>
      </ShowcaseSection>
      <SiteFooter isHome />
    </div>
  ),
};
