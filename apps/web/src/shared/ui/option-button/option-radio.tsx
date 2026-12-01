import type { ReactNode } from 'react';
import { classNames } from '@/shared/lib';
import { OPTION_STATUS } from './option-status';
import type { OptionStatus } from './option-status';
import { OPTION_BASE_CLASS, OPTION_STATUS_CLASS } from './option-styles';
import { StatusMark } from './status-mark';

export interface OptionRadioProps {
  name: string;
  value: string;
  label: string;
  isChecked: boolean;
  status?: OptionStatus;
  isDisabled?: boolean;
  onSelect: () => void;
}

export const OptionRadio = ({
  name,
  value,
  label,
  isChecked,
  status = OPTION_STATUS.IDLE,
  isDisabled = false,
  onSelect,
}: OptionRadioProps): ReactNode => (
  <label
    className={classNames(
      OPTION_BASE_CLASS,
      'has-disabled:cursor-default has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent',
      status === OPTION_STATUS.IDLE && isChecked ? 'border-ink' : OPTION_STATUS_CLASS[status],
    )}
  >
    <span className="flex items-center gap-3">
      <input
        type="radio"
        name={name}
        value={value}
        checked={isChecked}
        disabled={isDisabled}
        onChange={onSelect}
        className="h-4.5 w-4.5 flex-none cursor-pointer rounded-full border-2 border-muted bg-card transition-[border] checked:border-5 checked:border-ink disabled:cursor-default"
      />
      <span>{label}</span>
    </span>{' '}
    <StatusMark status={status} />
  </label>
);
