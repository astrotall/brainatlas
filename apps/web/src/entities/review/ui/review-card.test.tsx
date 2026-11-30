import { render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { describe, expect, it } from 'vitest';
import { i18n } from '@/shared/i18n';
import type { Review } from '../model/review';
import { ReviewCard } from './review-card';

const REVIEW: Review = {
  id: '6f1c8f7e-2f7a-4b4f-9a39-1d1f6f0d8a10',
  rating: 4,
  text: 'Понятно и без воды.',
  lang: 'ru',
  translated: false,
  createdAt: '2026-03-05T12:00:00Z',
};

const renderCard = (review: Review): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <ReviewCard review={review} />
    </I18nextProvider>,
  );
};

describe('ReviewCard', () => {
  it('shows the rating as one labelled image and the date as the caption', () => {
    renderCard(REVIEW);

    expect(
      screen.getByRole('img', { name: i18n.t('rating.value', { count: 4 }) }),
    ).toBeInTheDocument();
    expect(screen.getByText('5 марта 2026 г.')).toBeInTheDocument();
  });

  it('marks a translated review as translated', () => {
    renderCard({ ...REVIEW, translated: true });

    expect(screen.getByText(/переведено/)).toBeInTheDocument();
  });

  it.each([
    '<img src=x onerror=alert(1)>',
    '<script>alert(1)</script>',
    '**bold** [link](https://example.com)',
  ])('renders %j as plain text, never as markup', (text) => {
    renderCard({ ...REVIEW, text });

    expect(screen.getByText(text)).toBeInTheDocument();
    expect(document.querySelector('blockquote img, blockquote script, blockquote a')).toBeNull();
  });

  it('signs the review with its author, isolated from the surrounding text', () => {
    renderCard({ ...REVIEW, name: 'אנה' });

    const name = screen.getByText('אנה');
    expect(name.tagName).toBe('BDI');
    expect(name.closest('figcaption')).not.toBeNull();
  });

  it('shows the name as plain text, markup included', () => {
    renderCard({ ...REVIEW, name: '<b>Анна</b>' });

    expect(screen.getByText('<b>Анна</b>')).toBeInTheDocument();
  });

  it('leaves the caption to the date when a review has no name', () => {
    const { container } = render(
      <I18nextProvider i18n={i18n}>
        <ReviewCard review={REVIEW} />
      </I18nextProvider>,
    );

    expect(container.querySelector('bdi')).toBeNull();
  });
});
