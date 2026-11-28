import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { fn } from 'storybook/test';
import { Button } from './button';
import { BUTTON_SIZE, BUTTON_VARIANT } from './button-styles';

const meta = {
  title: 'shared/ui/Button',
  component: Button,
  args: { children: 'Начать изучение →', onClick: fn() },
  argTypes: {
    variant: { control: 'inline-radio', options: Object.values(BUTTON_VARIANT) },
    size: { control: 'inline-radio', options: Object.values(BUTTON_SIZE) },
  },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Button>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Primary: Story = {};

export const Outline: Story = {
  args: { variant: BUTTON_VARIANT.OUTLINE, children: 'Написать ещё один' },
};

export const Ghost: Story = {
  args: { variant: BUTTON_VARIANT.GHOST, children: 'Открыть 3D-атлас' },
};

export const Small: Story = {
  args: { variant: BUTTON_VARIANT.OUTLINE, size: BUTTON_SIZE.SMALL, children: 'Тёмная' },
};

export const Disabled: Story = { args: { disabled: true } };
