import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { PageHeading } from './page-heading';

const meta = {
  title: 'shared/ui/PageHeading',
  component: PageHeading,
  args: {
    eyebrow: 'Нейробиология для любознательных',
    title: 'Мозг — не загадка. Это система, которую можно изучить.',
    lead: 'Изучай нейроны, органы чувств, память, сон и движение через понятные объяснения, интерактивный атлас и научные источники.',
  },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof PageHeading>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Hero: Story = {};

export const TitleOnly: Story = { render: () => <PageHeading title="Тетрадь" /> };
