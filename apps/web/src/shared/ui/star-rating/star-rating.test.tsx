import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { StarRating } from './star-rating';
import { STAR_RATING_MAX } from './star-rating-scale';

const filledStars = (): number =>
  screen.getByRole('img').querySelectorAll('svg[fill="currentColor"]').length;

describe('StarRating', () => {
  it.each([0, 1, 4, STAR_RATING_MAX])('fills exactly %i stars', (value) => {
    render(<StarRating value={value} label={`${String(value)} of 5`} />);

    expect(filledStars()).toBe(value);
  });

  it('exposes the rating as one labelled image, not five unlabelled stars', () => {
    render(<StarRating value={3} label="3 of 5" />);

    expect(screen.getByRole('img', { name: '3 of 5' })).toBeInTheDocument();
  });
});
