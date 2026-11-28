import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import { classNames } from '@/shared/lib';
import { FIELD_CONTROL_CLASS, FIELD_LABEL_CLASS } from './field-styles';

export interface TextFieldProps extends Omit<ComponentPropsWithoutRef<'input'>, 'id'> {
  id: string;
  label: string;
}

export const TextField = ({ id, label, className, ...props }: TextFieldProps): ReactNode => (
  <div className={classNames('flex flex-col gap-2.5', className)}>
    <label htmlFor={id} className={FIELD_LABEL_CLASS}>
      {label}
    </label>
    <input id={id} className={classNames(FIELD_CONTROL_CLASS, 'min-h-12')} {...props} />
  </div>
);
