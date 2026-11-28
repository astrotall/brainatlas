import type { ReactNode } from 'react';
import { classNames } from '@/shared/lib';

export interface PanelProps {
  children: ReactNode;
  className?: string;
}

export const Panel = ({ children, className }: PanelProps): ReactNode => (
  <div className={classNames('rounded-panel border border-line bg-card p-6 md:p-10', className)}>
    {children}
  </div>
);
