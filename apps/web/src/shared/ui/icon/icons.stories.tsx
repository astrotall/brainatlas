import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { Icon, ICON, ICON_NAMES } from './icons';

const meta = {
  title: 'shared/ui/Icon',
  component: Icon,
  args: { name: ICON.STAR, isFilled: false, className: 'h-8 w-8' },
  argTypes: { name: { control: 'select', options: ICON_NAMES } },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Icon>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Single: Story = {};

export const All: Story = {
  render: () => (
    <div className="flex flex-wrap gap-8">
      {ICON_NAMES.map((name) => (
        <div key={name} className="flex flex-col items-center gap-2">
          <Icon name={name} className="h-8 w-8" />
          <code className="text-fine text-muted">{name}</code>
        </div>
      ))}
    </div>
  ),
};
