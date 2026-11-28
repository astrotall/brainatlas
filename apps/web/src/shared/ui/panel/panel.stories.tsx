import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { Panel } from './panel';

const meta = {
  title: 'shared/ui/Panel',
  component: Panel,
  args: {
    children: (
      <div className="flex flex-col gap-2.5">
        <h3 className="m-0 text-heading-lg font-extrabold tracking-heading">
          Тетрадь и тематический тренажёр
        </h3>
        <p className="m-0 text-body text-muted">
          Ищи темы, записывай заметки и проходи короткие тесты с объяснениями.
        </p>
      </div>
    ),
  },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Panel>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};
