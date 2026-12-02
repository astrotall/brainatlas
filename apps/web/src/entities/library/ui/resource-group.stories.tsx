import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { BRAND_COLOR } from '@/shared/config';
import { ResourceGroup } from './resource-group';

const meta = {
  title: 'entities/library/ResourceGroup',
  component: ResourceGroup,
  args: {
    title: 'Атласы и базы данных',
    tag: 'НАЧНИ ЗДЕСЬ',
    color: BRAND_COLOR.BLUE,
    links: [
      {
        id: 'allen',
        label: 'Allen Human Brain Atlas',
        href: 'https://human.brain-map.org/',
        description: 'Экспрессия генов, МРТ и инструменты просмотра данных.',
      },
      {
        id: 'brainfacts',
        label: 'BrainFacts.org',
        href: 'https://www.brainfacts.org/',
        description: 'Объяснения по анатомии, функциям и методам нейронауки.',
      },
      { id: 'pubmed', label: 'PubMed', href: 'https://pubmed.ncbi.nlm.nih.gov/' },
    ],
  },
  decorators: [
    (Story) => (
      <div className="max-w-xl p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof ResourceGroup>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};
