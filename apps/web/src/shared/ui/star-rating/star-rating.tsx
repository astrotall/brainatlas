import type { ReactNode } from 'react';
import { Icon, ICON } from '../icon/icons';
import { STAR_VALUES } from './star-rating-scale';

export interface StarRatingProps {
  value: number;
  label: string;
}

export const StarRating = ({ value, label }: StarRatingProps): ReactNode => (
  <div role="img" aria-label={label} className="flex gap-0.75 text-ink">
    {STAR_VALUES.map((star) => (
      <Icon key={star} name={ICON.STAR} isFilled={star <= value} className="h-4.5 w-4.5" />
    ))}
  </div>
);
