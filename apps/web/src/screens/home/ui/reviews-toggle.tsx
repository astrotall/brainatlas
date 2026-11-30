import type { ReactNode } from 'react';
import { classNames } from '@/shared/lib';
import { Button, BUTTON_VARIANT, Icon, ICON } from '@/shared/ui';

export interface ReviewsToggleProps {
  label: string;
  isExpanded: boolean;
  controls: string;
  onToggle: () => void;
}

export const ReviewsToggle = ({
  label,
  isExpanded,
  controls,
  onToggle,
}: ReviewsToggleProps): ReactNode => (
  <Button
    variant={BUTTON_VARIANT.OUTLINE}
    aria-expanded={isExpanded}
    aria-controls={controls}
    onClick={onToggle}
    className="self-start"
  >
    {label}
    <Icon
      name={ICON.CHEVRON_DOWN}
      className={classNames(
        'h-5 w-5 transition-transform duration-200 motion-reduce:transition-none',
        isExpanded && 'rotate-180',
      )}
    />
  </Button>
);
