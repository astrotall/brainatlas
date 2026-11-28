import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import { classNames } from '@/shared/lib';
import { FIELD_CONTROL_CLASS, FIELD_LABEL_CLASS } from './field-styles';

const DEFAULT_ROWS = 5;

export interface TextAreaProps extends Omit<ComponentPropsWithoutRef<'textarea'>, 'id'> {
  id: string;
  label: string;
}

export const TextArea = ({
  id,
  label,
  rows = DEFAULT_ROWS,
  className,
  ...props
}: TextAreaProps): ReactNode => (
  <div className={classNames('flex flex-col gap-2.5', className)}>
    <label htmlFor={id} className={FIELD_LABEL_CLASS}>
      {label}
    </label>
    <textarea
      id={id}
      rows={rows}
      className={classNames(FIELD_CONTROL_CLASS, 'resize-y py-3.5')}
      {...props}
    />
  </div>
);
