import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { NUMBERED_LIST_LAYOUT, NumberedList } from './numbered-list';

const meta = {
  title: 'shared/ui/NumberedList',
  component: NumberedList,
  args: {
    items: [
      {
        id: 'neuron',
        title: 'Нейрон и электрический сигнал',
        text: 'Части нейрона, потенциал действия, миелин и передача сигнала.',
      },
      {
        id: 'synapse',
        title: 'Синапсы и нейромедиаторы',
        text: 'Как клетки обмениваются сигналами и меняют силу связей.',
      },
      {
        id: 'anatomy',
        title: 'Анатомия и функциональные сети',
        text: 'Кора, подкорковые структуры и проводящие пути.',
      },
      {
        id: 'senses',
        title: 'Ощущение и восприятие',
        text: 'Как сигналы проходят от рецепторов к мозгу.',
      },
    ],
  },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof NumberedList>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Rows: Story = {};

export const Links: Story = {
  args: {
    items: [
      {
        id: 'neuron',
        title: 'Нейрон и электрический сигнал',
        text: 'Части нейрона, потенциал действия, миелин и передача сигнала.',
        link: { href: '#neuron', label: 'Открыть урок' },
      },
      {
        id: 'synapse',
        title: 'Синапсы и нейромедиаторы',
        text: 'Как клетки обмениваются сигналами и меняют силу связей.',
        link: { href: '#synapse', label: 'Открыть урок' },
      },
    ],
  },
};

export const Steps: Story = {
  args: {
    layout: NUMBERED_LIST_LAYOUT.STEPS,
    items: [
      { id: 'find', title: 'Найди', text: 'Выбери область по названию или коснись её на модели.' },
      {
        id: 'understand',
        title: 'Пойми',
        text: 'Прочитай краткое описание функции и соседних структур.',
      },
      { id: 'connect', title: 'Свяжи', text: 'Проследи путь сигнала и соотнеси его с темой.' },
      { id: 'check', title: 'Проверь', text: 'Закрепи знания вопросами и повторением терминов.' },
    ],
  },
};
