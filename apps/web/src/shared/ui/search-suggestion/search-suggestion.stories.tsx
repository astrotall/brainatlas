import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { fn } from 'storybook/test';
import { SearchSuggestion } from './search-suggestion';

const meta = {
  title: 'shared/ui/SearchSuggestion',
  component: SearchSuggestion,
  args: { label: 'Возможно, вы имели в виду', suggestion: 'гиппокамп', onApply: fn() },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof SearchSuggestion>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};
