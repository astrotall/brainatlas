import type { ReactNode } from 'react';
import { classNames } from '@/shared/lib';
import { OPTION_STATUS } from './option-status';
import type { OptionStatus } from './option-status';
import { OPTION_BASE_CLASS, OPTION_STATUS_CLASS } from './option-styles';
import { StatusMark } from './status-mark';

export interface OptionButtonProps {
  label: string;
  status?: OptionStatus;
  statusLabel?: string;
  isDisabled?: boolean;
  onSelect: () => void;
}

export const OptionButton = ({
  label,
  status = OPTION_STATUS.IDLE,
  statusLabel,
  isDisabled = false,
  onSelect,
}: OptionButtonProps): ReactNode => (
  <button
    type="button"
    disabled={isDisabled}
    onClick={onSelect}
    className={classNames(
      OPTION_BASE_CLASS,
      'disabled:cursor-default',
      OPTION_STATUS_CLASS[status],
    )}
  >
    <span>{label}</span>{' '}
    <span className="flex items-center gap-2 text-small font-bold">
      {statusLabel}
      <StatusMark status={status} />
    </span>
  </button>
);
