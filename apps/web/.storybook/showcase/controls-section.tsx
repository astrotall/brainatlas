import { useState } from 'react';
import type { ReactNode } from 'react';
import {
  Button,
  BUTTON_SIZE,
  BUTTON_VARIANT,
  ButtonLink,
  SegmentedControl,
  StarRating,
  StarRatingInput,
  TEXT_LINK_UNDERLINE,
  TextLink,
} from '../../src/shared/ui';
import { FieldsShowcase } from './fields-showcase';
import { ShowcaseItem } from './showcase-item';
import { ShowcaseSection } from './showcase-section';

const LANGUAGES = [
  { value: 'ru', label: 'RU', ariaLabel: 'Русский' },
  { value: 'en', label: 'EN', ariaLabel: 'English' },
] as const;

export const ControlsSection = (): ReactNode => {
  const [language, setLanguage] = useState<string>('ru');
  const [rating, setRating] = useState(3);

  return (
    <ShowcaseSection title="shared/ui · controls">
      <div className="grid gap-10 md:grid-cols-2">
        <ShowcaseItem name="Button">
          <div className="flex flex-wrap items-center gap-3">
            <Button>Начать изучение →</Button>
            <Button variant={BUTTON_VARIANT.OUTLINE}>Написать ещё один</Button>
            <Button variant={BUTTON_VARIANT.GHOST}>Открыть 3D-атлас</Button>
            <Button variant={BUTTON_VARIANT.OUTLINE} size={BUTTON_SIZE.SMALL}>
              Тёмная
            </Button>
            <Button disabled>Disabled</Button>
          </div>
        </ShowcaseItem>
        <ShowcaseItem name="ButtonLink · TextLink">
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
            <ButtonLink href="#showcase">Открыть тетрадь →</ButtonLink>
            <TextLink href="#showcase">Открыть полный атлас</TextLink>
            <TextLink href="https://www.brainfacts.org/" isExternal>
              BrainFacts.org
            </TextLink>
            <TextLink href="#showcase" underline={TEXT_LINK_UNDERLINE.ALWAYS}>
              LICENSE-freesurfer.txt
            </TextLink>
          </div>
        </ShowcaseItem>
        <ShowcaseItem name="SegmentedControl">
          <SegmentedControl
            label="Язык"
            options={LANGUAGES}
            value={language}
            onChange={setLanguage}
          />
        </ShowcaseItem>
        <ShowcaseItem name="StarRating · StarRatingInput">
          <div className="flex flex-wrap items-center gap-6">
            <StarRating value={4} label="4 из 5" />
            <StarRatingInput
              label="Оценка"
              value={rating}
              getStarLabel={(star) => `${String(star)} из 5`}
              onChange={setRating}
            />
          </div>
        </ShowcaseItem>
        <FieldsShowcase />
      </div>
    </ShowcaseSection>
  );
};
