import type { ReactNode } from 'react';
import {
  Icon,
  ICON_NAMES,
  Logo,
  NUMBERED_LIST_LAYOUT,
  NumberedList,
  PageHeading,
  Panel,
  SectionHeading,
  Stat,
} from '../../src/shared/ui';
import { ShowcaseItem } from './showcase-item';
import { ShowcaseSection } from './showcase-section';

const TOPICS = [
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
];

const STEPS = [
  { id: 'find', title: 'Найди', text: 'Выбери область по названию или коснись её на модели.' },
  { id: 'understand', title: 'Пойми', text: 'Прочитай краткое описание функции.' },
  { id: 'connect', title: 'Свяжи', text: 'Проследи путь сигнала.' },
  { id: 'check', title: 'Проверь', text: 'Закрепи знания вопросами.' },
];

export const ContentSection = (): ReactNode => (
  <ShowcaseSection title="shared/ui · content">
    <ShowcaseItem name="PageHeading">
      <PageHeading
        eyebrow="Нейробиология для любознательных"
        title="Мозг — не загадка. Это система, которую можно изучить."
        lead="Изучай нейроны, органы чувств, память, сон и движение через понятные объяснения."
      />
    </ShowcaseItem>
    <ShowcaseItem name="SectionHeading">
      <SectionHeading
        title="Собери карту знаний — от клетки до целого мозга"
        intro="Начинай с основ или переходи сразу к интересующей теме."
      />
    </ShowcaseItem>
    <ShowcaseItem name="NumberedList · rows">
      <NumberedList items={TOPICS} />
    </ShowcaseItem>
    <ShowcaseItem name="NumberedList · steps">
      <NumberedList items={STEPS} layout={NUMBERED_LIST_LAYOUT.STEPS} />
    </ShowcaseItem>
    <div className="grid gap-10 md:grid-cols-2">
      <ShowcaseItem name="Stat">
        <div className="flex flex-wrap gap-10">
          <Stat value="28" label="структур" />
          <Stat value="13" label="процессов в анимации" />
          <Stat value="9" label="нейромедиаторов" />
        </div>
      </ShowcaseItem>
      <ShowcaseItem name="Logo · icons">
        <div className="flex flex-wrap items-center gap-6">
          <Logo
            href="#showcase"
            name="Neuroctivity"
            tagline="we are CONNECTED."
            label="Neuroctivity"
          />
          {ICON_NAMES.map((name) => (
            <Icon key={name} name={name} className="h-6 w-6" />
          ))}
        </div>
      </ShowcaseItem>
    </div>
    <ShowcaseItem name="Panel">
      <Panel>
        <h3 className="m-0 text-heading-lg font-extrabold tracking-heading">
          Тетрадь и тематический тренажёр
        </h3>
        <p className="m-0 text-body text-muted">
          Ищи темы, записывай заметки и проходи короткие тесты.
        </p>
      </Panel>
    </ShowcaseItem>
  </ShowcaseSection>
);
