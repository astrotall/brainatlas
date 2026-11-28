import type { ReactNode } from 'react';

export interface ShowcaseItemProps {
  name: string;
  children: ReactNode;
}

export const ShowcaseItem = ({ name, children }: ShowcaseItemProps): ReactNode => (
  <div className="flex min-w-0 flex-col gap-3">
    <code className="text-fine text-muted">{name}</code>
    {children}
  </div>
);
