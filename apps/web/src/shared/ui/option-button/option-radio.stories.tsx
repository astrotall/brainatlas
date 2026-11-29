import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { fn } from 'storybook/test';
import { OptionRadio } from './option-radio';
import { OPTION_STATUS } from './option-status';

const meta = {
  title: 'shared/ui/OptionRadio',
  component: OptionRadio,
  args: {
    name: 'question',
    value: 'a',
    label: 'Дендриты',
    isChecked: false,
    onSelect: fn(),
  },
  argTypes: { status: { control: 'inline-radio', options: Object.values(OPTION_STATUS) } },
  decorators: [
    (Story) => (
      <div className="max-w-md p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof OptionRadio>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Idle: Story = {};

export const Checked: Story = { args: { isChecked: true } };

export const Correct: Story = {
  args: { isChecked: true, isDisabled: true, status: OPTION_STATUS.CORRECT },
};

export const Incorrect: Story = {
  args: { isChecked: true, isDisabled: true, status: OPTION_STATUS.INCORRECT },
};
