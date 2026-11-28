import type { ReactNode } from 'react';
import { OPTION_STATUS, OptionButton, SelectField, TextArea, TextField } from '../../src/shared/ui';
import { ShowcaseItem } from './showcase-item';

const FILTERS = [
  { value: 'all', label: 'Все темы' },
  { value: 'memory', label: 'Память и пластичность' },
];

const noop = (): void => undefined;

export const FieldsShowcase = (): ReactNode => (
  <>
    <ShowcaseItem name="TextField · SelectField · TextArea">
      <div className="flex flex-col gap-6">
        <TextField
          id="showcase-search"
          type="search"
          label="Поиск по темам"
          placeholder="Например, синапс"
        />
        <SelectField id="showcase-filter" label="Раздел" options={FILTERS} />
        <TextArea
          id="showcase-notes"
          label="Заметки"
          placeholder="Записывай мысли по теме"
          rows={3}
        />
      </div>
    </ShowcaseItem>
    <ShowcaseItem name="OptionButton">
      <div className="flex flex-col gap-3">
        <OptionButton label="Миелиновая оболочка" onSelect={noop} />
        <OptionButton
          label="Аксон"
          status={OPTION_STATUS.CORRECT}
          statusLabel="Верно"
          isDisabled
          onSelect={noop}
        />
        <OptionButton
          label="Дендрит"
          status={OPTION_STATUS.INCORRECT}
          statusLabel="Не совсем"
          isDisabled
          onSelect={noop}
        />
      </div>
    </ShowcaseItem>
  </>
);
