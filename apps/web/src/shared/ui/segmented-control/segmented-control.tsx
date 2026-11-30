import type { ReactNode } from 'react';
import { classNames } from '@/shared/lib';

export interface SegmentedOption<Value extends string> {
  value: Value;
  label: ReactNode;
  ariaLabel?: string;
}

export interface SegmentedControlProps<Value extends string> {
  label: string;
  options: readonly SegmentedOption<Value>[];
  value: Value;
  onChange: (value: Value) => void;
}

export const SegmentedControl = <Value extends string>({
  label,
  options,
  value,
  onChange,
}: SegmentedControlProps<Value>): ReactNode => (
  <div role="group" aria-label={label} className="flex rounded-full p-0.75">
    {options.map((option) => {
      const isSelected = option.value === value;
      return (
        <button
          key={option.value}
          type="button"
          aria-pressed={isSelected}
          aria-label={option.ariaLabel}
          onClick={() => {
            onChange(option.value);
          }}
          className={classNames(
            'flex min-h-9.5 min-w-11 cursor-pointer items-center justify-center rounded-full border-0 px-2 text-fine font-bold',
            isSelected ? 'bg-accent text-on-accent' : 'bg-transparent text-muted hover:text-ink',
          )}
        >
          {option.label}
        </button>
      );
    })}
  </div>
);
