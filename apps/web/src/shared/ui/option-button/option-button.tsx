import type { ReactNode } from 'react';
import { classNames } from '@/shared/lib';
import { OPTION_STATUS } from './option-status';
import type { OptionStatus } from './option-status';
import { StatusMark } from './status-mark';

const STATUS_CLASS: Readonly<Record<OptionStatus, string>> = {
  [OPTION_STATUS.IDLE]: 'border-line enabled:hover:border-muted',
  [OPTION_STATUS.CORRECT]: 'border-brand-green',
  [OPTION_STATUS.INCORRECT]: 'border-brand-red',
};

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
      'flex min-h-13 w-full cursor-pointer items-center justify-between gap-3 rounded-panel border-2 bg-transparent px-4.5 text-left text-body font-semibold text-ink disabled:cursor-default',
      STATUS_CLASS[status],
    )}
  >
    <span>{label}</span>{' '}
    <span className="flex items-center gap-2 text-small font-bold">
      {statusLabel}
      <StatusMark status={status} />
    </span>
  </button>
);
