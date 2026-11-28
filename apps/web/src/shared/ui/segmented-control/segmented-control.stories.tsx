import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { SegmentedControl } from './segmented-control';
import type { SegmentedOption } from './segmented-control';

const OPTIONS: readonly SegmentedOption<string>[] = [
  { value: 'ru', label: 'RU', ariaLabel: 'Русский' },
  { value: 'en', label: 'EN', ariaLabel: 'English' },
];

const Interactive = (): ReactNode => {
  const [value, setValue] = useState('ru');
  return <SegmentedControl label="Язык" options={OPTIONS} value={value} onChange={setValue} />;
};

const meta = {
  title: 'shared/ui/SegmentedControl',
  component: Interactive,
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Interactive>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};
