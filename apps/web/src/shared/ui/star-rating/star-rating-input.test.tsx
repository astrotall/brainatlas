import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { StarRatingInput } from './star-rating-input';
import { STAR_RATING_MAX } from './star-rating-scale';

const starLabel = (star: number): string => `${String(star)} of 5`;

describe('StarRatingInput', () => {
  it('offers one labelled button per star inside a named group', () => {
    render(
      <StarRatingInput label="Rating" value={0} getStarLabel={starLabel} onChange={vi.fn()} />,
    );

    expect(screen.getByRole('group', { name: 'Rating' })).toBeInTheDocument();
    expect(screen.getAllByRole('button')).toHaveLength(STAR_RATING_MAX);
  });

  it.each([1, 3, 5])('reports %i when that star is picked', async (star) => {
    const onChange = vi.fn();
    render(
      <StarRatingInput label="Rating" value={0} getStarLabel={starLabel} onChange={onChange} />,
    );

    await userEvent.click(screen.getByRole('button', { name: starLabel(star) }));

    expect(onChange).toHaveBeenCalledExactlyOnceWith(star);
  });

  it('marks only the chosen star as pressed', () => {
    render(
      <StarRatingInput label="Rating" value={3} getStarLabel={starLabel} onChange={vi.fn()} />,
    );

    const pressed = screen.getAllByRole('button', { pressed: true });

    expect(pressed).toHaveLength(1);
    expect(pressed[0]).toHaveAccessibleName(starLabel(3));
  });

  it('marks nothing as pressed when no rating is chosen', () => {
    render(
      <StarRatingInput label="Rating" value={0} getStarLabel={starLabel} onChange={vi.fn()} />,
    );

    expect(screen.queryAllByRole('button', { pressed: true })).toHaveLength(0);
  });
});
