import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { Logo } from './logo';

const meta = {
  title: 'shared/ui/Logo',
  component: Logo,
  args: {
    href: '#top',
    name: 'Neuroctivity',
    tagline: 'we are CONNECTED.',
    label: 'Neuroctivity — на главную',
  },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Logo>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};
