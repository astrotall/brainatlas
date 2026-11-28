import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { fn } from 'storybook/test';
import { OptionButton } from './option-button';
import { OPTION_STATUS } from './option-status';

const meta = {
  title: 'shared/ui/OptionButton',
  component: OptionButton,
  args: { label: 'Миелиновая оболочка', onSelect: fn() },
  argTypes: { status: { control: 'inline-radio', options: Object.values(OPTION_STATUS) } },
  decorators: [
    (Story) => (
      <div className="max-w-md p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof OptionButton>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Idle: Story = {};

export const Correct: Story = {
  args: { status: OPTION_STATUS.CORRECT, statusLabel: 'Верно', isDisabled: true },
};

export const Incorrect: Story = {
  args: { status: OPTION_STATUS.INCORRECT, statusLabel: 'Не совсем', isDisabled: true },
};
