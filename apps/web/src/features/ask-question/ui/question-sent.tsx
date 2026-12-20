import type { ReactNode } from 'react';
import { Button, BUTTON_VARIANT, Icon, ICON, Panel } from '@/shared/ui';

export interface QuestionSentProps {
  title: string;
  text: string;
  againLabel: string;
  onAgain: () => void;
}

export const QuestionSent = ({
  title,
  text,
  againLabel,
  onAgain,
}: QuestionSentProps): ReactNode => (
  <Panel className="flex flex-col items-start gap-4">
    <Icon name={ICON.CHECK_CIRCLE} className="h-10 w-10 text-brand-green" />
    <h2 className="m-0 text-heading-md font-extrabold tracking-heading" role="status">
      {title}
    </h2>
    <p className="m-0 text-body text-muted">{text}</p>
    <Button variant={BUTTON_VARIANT.OUTLINE} onClick={onAgain}>
      {againLabel}
    </Button>
  </Panel>
);
