import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import { classNames } from '@/shared/lib';
import { Icon, ICON } from '../icon/icons';
import { FIELD_CONTROL_CLASS, FIELD_LABEL_CLASS } from './field-styles';

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectFieldProps extends Omit<ComponentPropsWithoutRef<'select'>, 'id'> {
  id: string;
  label: string;
  options: readonly SelectOption[];
}

export const SelectField = ({
  id,
  label,
  options,
  className,
  ...props
}: SelectFieldProps): ReactNode => (
  <div className={classNames('flex flex-col gap-2.5', className)}>
    <label htmlFor={id} className={FIELD_LABEL_CLASS}>
      {label}
    </label>
    <div className="relative">
      <select
        id={id}
        className={classNames(FIELD_CONTROL_CLASS, 'min-h-12 cursor-pointer pr-8')}
        {...props}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <Icon
        name={ICON.CHEVRON_DOWN}
        className="pointer-events-none absolute top-1/2 right-1 h-5 w-5 -translate-y-1/2 text-muted"
      />
    </div>
  </div>
);
