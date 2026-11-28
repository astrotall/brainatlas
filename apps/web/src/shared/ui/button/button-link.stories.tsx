import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { ButtonLink } from './button-link';
import { BUTTON_VARIANT } from './button-styles';

const meta = {
  title: 'shared/ui/ButtonLink',
  component: ButtonLink,
  args: { href: '#course', children: 'Открыть тетрадь →' },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof ButtonLink>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Primary: Story = {};

export const Ghost: Story = { args: { variant: BUTTON_VARIANT.GHOST, children: 'Общий квиз' } };
