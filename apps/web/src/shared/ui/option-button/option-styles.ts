import { OPTION_STATUS } from './option-status';
import type { OptionStatus } from './option-status';

export const OPTION_STATUS_CLASS: Readonly<Record<OptionStatus, string>> = {
  [OPTION_STATUS.IDLE]: 'border-control enabled:hover:border-ink',
  [OPTION_STATUS.CORRECT]: 'border-brand-green',
  [OPTION_STATUS.INCORRECT]: 'border-brand-red',
};

export const OPTION_BASE_CLASS =
  'flex min-h-13 w-full cursor-pointer items-center justify-between gap-3 rounded-panel border-2 bg-transparent px-4.5 py-3 text-left text-body font-semibold text-ink';
