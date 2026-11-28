import type { ReactNode } from 'react';
import { Button, BUTTON_VARIANT, Icon, ICON, Panel } from '@/shared/ui';

export interface ReviewSentProps {
  title: string;
  text: string;
  againLabel: string;
  onAgain: () => void;
}

export const ReviewSent = ({ title, text, againLabel, onAgain }: ReviewSentProps): ReactNode => (
  <Panel className="flex flex-col items-start gap-4">
    <Icon name={ICON.CHECK_CIRCLE} className="h-10 w-10 text-brand-green" />
    <h3 className="m-0 text-heading-md font-extrabold tracking-heading" role="status">
      {title}
    </h3>
    <p className="m-0 text-body text-muted">{text}</p>
    <Button variant={BUTTON_VARIANT.OUTLINE} onClick={onAgain}>
      {againLabel}
    </Button>
  </Panel>
);
