import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { Stat } from './stat';

const meta = {
  title: 'shared/ui/Stat',
  component: Stat,
  args: { value: '28', label: 'структур' },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Stat>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};
