import type { ReactNode } from 'react';
import { useErrorFocus } from '@/shared/lib';
import { Button, Panel, TextArea, TextField } from '@/shared/ui';
import { QUESTION_FIELD } from './error-message';
import type { QuestionField } from './error-message';

const FIELD_ID: Readonly<Record<QuestionField, string>> = {
  [QUESTION_FIELD.TEXT]: 'question-text',
  [QUESTION_FIELD.NAME]: 'question-name',
  [QUESTION_FIELD.CONTACT]: 'question-contact',
};
const HINT_ID: Readonly<Record<OptionalField, string>> = {
  [QUESTION_FIELD.NAME]: 'question-name-hint',
  [QUESTION_FIELD.CONTACT]: 'question-contact-hint',
};
const ERROR_ID = 'question-error';
const NAME_AUTOCOMPLETE = 'nickname';
const CONTACT_AUTOCOMPLETE = 'email';

type OptionalField = typeof QUESTION_FIELD.NAME | typeof QUESTION_FIELD.CONTACT;

interface OptionalTextFieldProps {
  field: OptionalField;
  label: string;
  placeholder: string;
  hint: string;
  value: string;
  autoComplete: string;
  isInvalid: boolean;
  error: ReactNode;
  onChange: (value: string) => void;
}

const OptionalTextField = ({
  field,
  label,
  placeholder,
  hint,
  value,
  autoComplete,
  isInvalid,
  error,
  onChange,
}: OptionalTextFieldProps): ReactNode => (
  <div className="flex flex-col gap-2.5">
    <TextField
      id={FIELD_ID[field]}
      label={label}
      placeholder={placeholder}
      value={value}
      autoComplete={autoComplete}
      spellCheck={false}
      aria-invalid={isInvalid}
      aria-describedby={isInvalid ? `${HINT_ID[field]} ${ERROR_ID}` : HINT_ID[field]}
      onChange={(event) => {
        onChange(event.target.value);
      }}
    />
    <p id={HINT_ID[field]} className="m-0 text-small text-muted">
      {hint}
    </p>
    {error}
  </div>
);

export interface QuestionFormLabels {
  form: string;
  text: string;
  placeholder: string;
  name: string;
  namePlaceholder: string;
  nameHint: string;
  contact: string;
  contactPlaceholder: string;
  contactHint: string;
  submit: string;
}

export interface QuestionFormProps {
  labels: QuestionFormLabels;
  text: string;
  name: string;
  contact: string;
  errorMessage: string | null;
  errorField: QuestionField | null;
  isSubmitting: boolean;
  isSubmitBlocked: boolean;
  turnstile: ReactNode;
  onTextChange: (text: string) => void;
  onNameChange: (name: string) => void;
  onContactChange: (contact: string) => void;
  onSubmit: () => void;
}

export const QuestionForm = ({
  labels,
  text,
  name,
  contact,
  errorMessage,
  errorField,
  isSubmitting,
  isSubmitBlocked,
  turnstile,
  onTextChange,
  onNameChange,
  onContactChange,
  onSubmit,
}: QuestionFormProps): ReactNode => {
  const isErrorAt = (field: QuestionField | null): boolean =>
    errorMessage !== null && errorField === field;
  const errorAt = (field: QuestionField | null): ReactNode =>
    isErrorAt(field) ? (
      <p id={ERROR_ID} role="alert" className="m-0 text-small font-semibold text-brand-red">
        {errorMessage}
      </p>
    ) : null;

  useErrorFocus(errorField === null ? null : FIELD_ID[errorField], isSubmitting);

  return (
    <Panel>
      <form aria-label={labels.form} noValidate action={onSubmit} className="flex flex-col gap-6">
        <div className="flex flex-col gap-2.5">
          <TextArea
            id={FIELD_ID[QUESTION_FIELD.TEXT]}
            label={labels.text}
            placeholder={labels.placeholder}
            value={text}
            required
            aria-invalid={isErrorAt(QUESTION_FIELD.TEXT)}
            aria-describedby={isErrorAt(QUESTION_FIELD.TEXT) ? ERROR_ID : undefined}
            onChange={(event) => {
              onTextChange(event.target.value);
            }}
          />
          {errorAt(QUESTION_FIELD.TEXT)}
        </div>
        <OptionalTextField
          field={QUESTION_FIELD.NAME}
          label={labels.name}
          placeholder={labels.namePlaceholder}
          hint={labels.nameHint}
          value={name}
          autoComplete={NAME_AUTOCOMPLETE}
          isInvalid={isErrorAt(QUESTION_FIELD.NAME)}
          error={errorAt(QUESTION_FIELD.NAME)}
          onChange={onNameChange}
        />
        <OptionalTextField
          field={QUESTION_FIELD.CONTACT}
          label={labels.contact}
          placeholder={labels.contactPlaceholder}
          hint={labels.contactHint}
          value={contact}
          autoComplete={CONTACT_AUTOCOMPLETE}
          isInvalid={isErrorAt(QUESTION_FIELD.CONTACT)}
          error={errorAt(QUESTION_FIELD.CONTACT)}
          onChange={onContactChange}
        />
        {turnstile}
        {errorAt(null)}
        <Button type="submit" disabled={isSubmitting || isSubmitBlocked} aria-busy={isSubmitting}>
          {labels.submit}
        </Button>
      </form>
    </Panel>
  );
};
