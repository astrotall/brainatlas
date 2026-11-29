import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { TopicList } from './topic-list';

const TOPICS = [
  { id: 'neuron', title: 'Нейрон и электрический сигнал' },
  { id: 'synapse', title: 'Синапсы и нейромедиаторы' },
  { id: 'anatomy', title: 'Анатомия и функциональные сети' },
  { id: 'senses', title: 'Ощущение и восприятие' },
];

const Interactive = (): ReactNode => {
  const [selectedId, setSelectedId] = useState<string | null>('synapse');
  return (
    <TopicList label="Темы" topics={TOPICS} selectedId={selectedId} onSelect={setSelectedId} />
  );
};

const WithCaptions = (): ReactNode => {
  const [selectedId, setSelectedId] = useState<string | null>('neuron');
  return (
    <TopicList
      label="Темы курса"
      count="2 / 10"
      topics={[
        { id: 'neuron', title: 'Нейрон: строение и функция', caption: 'Клетки и сигналы' },
        { id: 'memory', title: 'Память и нейропластичность', caption: 'Функции мозга' },
      ]}
      selectedId={selectedId}
      onSelect={setSelectedId}
    />
  );
};

const meta = {
  title: 'entities/topic/TopicList',
  component: Interactive,
  decorators: [
    (Story) => (
      <div className="max-w-sm p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Interactive>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};

export const CaptionsAndCount: Story = { render: () => <WithCaptions /> };
