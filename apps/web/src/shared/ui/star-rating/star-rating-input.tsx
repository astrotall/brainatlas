import type { ReactNode } from 'react';
import { Icon, ICON } from '../icon/icons';
import { STAR_VALUES } from './star-rating-scale';

export interface StarRatingInputProps {
  label: string;
  value: number;
  getStarLabel: (star: number) => string;
  onChange: (value: number) => void;
}

export const StarRatingInput = ({
  label,
  value,
  getStarLabel,
  onChange,
}: StarRatingInputProps): ReactNode => (
  <div role="group" aria-label={label} className="flex gap-1">
    {STAR_VALUES.map((star) => (
      <button
        key={star}
        type="button"
        aria-label={getStarLabel(star)}
        aria-pressed={star === value}
        onClick={() => {
          onChange(star);
        }}
        className="flex h-12 w-12 cursor-pointer items-center justify-center border-0 bg-transparent text-ink"
      >
        <Icon name={ICON.STAR} isFilled={star <= value} className="h-7 w-7" />
      </button>
    ))}
  </div>
);
