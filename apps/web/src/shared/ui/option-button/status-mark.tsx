import type { ReactNode } from 'react';
import { Icon, ICON } from '../icon/icons';
import { OPTION_STATUS } from './option-status';
import type { OptionStatus } from './option-status';

export interface StatusMarkProps {
  status: OptionStatus;
}

export const StatusMark = ({ status }: StatusMarkProps): ReactNode => {
  if (status === OPTION_STATUS.CORRECT) {
    return <Icon name={ICON.CHECK} className="h-5 w-5 flex-none text-brand-green" />;
  }
  if (status === OPTION_STATUS.INCORRECT) {
    return <Icon name={ICON.CROSS} className="h-5 w-5 flex-none text-brand-red" />;
  }
  return null;
};
