import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import { classNames } from '@/shared/lib';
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
    <select
      id={id}
      className={classNames(FIELD_CONTROL_CLASS, 'min-h-12 cursor-pointer')}
      {...props}
    >
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  </div>
);
