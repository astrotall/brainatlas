import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { SelectField } from './select-field';
import { TextArea } from './text-area';
import { TextField } from './text-field';

const meta = {
  title: 'shared/ui/Fields',
  component: TextField,
  args: { id: 'search', label: 'Поиск по темам', type: 'search', placeholder: 'Например, синапс' },
  decorators: [
    (Story) => (
      <div className="flex max-w-md flex-col gap-8 p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof TextField>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Text: Story = {};

export const Area: Story = {
  render: () => (
    <TextArea id="review" label="Ваш отзыв" placeholder="Что понравилось, чего не хватило" />
  ),
};

export const Select: Story = {
  render: () => (
    <SelectField
      id="filter"
      label="Раздел"
      options={[
        { value: 'all', label: 'Все темы' },
        { value: 'neuron', label: 'Нейрон и сигнал' },
        { value: 'memory', label: 'Память и пластичность' },
      ]}
    />
  ),
};
