import { useState } from 'react';
import type { ReactNode } from 'react';
import { ReviewCard } from '../../src/entities/review';
import { TopicList } from '../../src/entities/topic';
import { SubmitReview } from '../../src/features/submit-review';
import { ResourceGroup } from '../../src/entities/library';
import { TeamMemberCard } from '../../src/screens/home';
import { BRAND_COLOR, BRAND_COLORS, TURNSTILE_TEST_SITE_KEY } from '../../src/shared/config';
import { ShowcaseItem } from './showcase-item';
import { ShowcaseSection } from './showcase-section';

const SEND_DELAY_MS = 800;

const REVIEW = {
  id: '6f1c8f7e-2f7a-4b4f-9a39-1d1f6f0d8a10',
  rating: 5,
  text: 'Здесь будет текст одобренного отзыва. Длинные отзывы переносятся на несколько строк.',
  lang: 'ru',
  translated: false,
  createdAt: '2026-03-05T12:00:00Z',
} as const;

const TOPICS = [
  { id: 'neuron', title: 'Нейрон и электрический сигнал' },
  { id: 'synapse', title: 'Синапсы и нейромедиаторы' },
  { id: 'anatomy', title: 'Анатомия и функциональные сети' },
];

const LINKS = [
  {
    id: 'allen',
    label: 'Allen Human Brain Atlas',
    href: 'https://human.brain-map.org/',
    description: 'Экспрессия генов, МРТ и инструменты просмотра данных.',
  },
  { id: 'pubmed', label: 'PubMed', href: 'https://pubmed.ncbi.nlm.nih.gov/' },
];

const sendAfterDelay = (): Promise<void> =>
  new Promise((resolve) => {
    setTimeout(resolve, SEND_DELAY_MS);
  });

export const DomainSection = (): ReactNode => {
  const [topicId, setTopicId] = useState<string | null>('synapse');

  return (
    <ShowcaseSection title="entities · features · screens/home">
      <div className="grid gap-12 md:grid-cols-2">
        <div className="flex flex-col gap-10">
          <ShowcaseItem name="entities/review · ReviewCard">
            <ReviewCard review={REVIEW} />
            <ReviewCard review={{ ...REVIEW, rating: 4, translated: true }} />
          </ShowcaseItem>
          <ShowcaseItem name="entities/topic · TopicList">
            <TopicList label="Темы" topics={TOPICS} selectedId={topicId} onSelect={setTopicId} />
          </ShowcaseItem>
        </div>
        <ShowcaseItem name="features/submit-review · SubmitReview">
          <SubmitReview onSubmit={sendAfterDelay} siteKey={TURNSTILE_TEST_SITE_KEY} />
        </ShowcaseItem>
        <ShowcaseItem name="entities/library · ResourceGroup">
          <ResourceGroup
            title="Атласы и базы данных"
            tag="START HERE"
            color={BRAND_COLOR.BLUE}
            links={LINKS}
          />
        </ShowcaseItem>
        <ShowcaseItem name="screens/home · TeamMemberCard">
          <div className="grid grid-cols-2 gap-6">
            {BRAND_COLORS.slice(0, 4).map((color) => (
              <TeamMemberCard key={color} name="[ Имя Фамилия ]" role="[ Роль ]" color={color} />
            ))}
          </div>
        </ShowcaseItem>
      </div>
    </ShowcaseSection>
  );
};
