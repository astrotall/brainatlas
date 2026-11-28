import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { NumberedList } from '../numbered-list/numbered-list';
import { Section } from './section';
import { SectionHeading } from './section-heading';

const meta = {
  title: 'shared/ui/Section',
  component: Section,
  args: {
    id: 'course',
    children: (
      <>
        <SectionHeading
          title="Собери карту знаний — от клетки до целого мозга"
          intro="Начинай с основ или переходи сразу к интересующей теме. В каждом разделе связываются структура, функция и доказательства."
        />
        <NumberedList
          items={[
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
          ]}
        />
      </>
    ),
  },
} satisfies Meta<typeof Section>;

export default meta;

type Story = StoryObj<typeof meta>;

export const WithHeadingAndList: Story = {};
