import type { ReactNode } from 'react';
import { useErrorFocus } from '@/shared/lib';
import { Button, Panel, TextArea, TextField } from '@/shared/ui';
import { QUESTION_FIELD } from './error-message';
import type { QuestionField } from './error-message';

const FIELD_ID: Readonly<Record<QuestionField, string>> = {
  [QUESTION_FIELD.TEXT]: 'question-text',
  [QUESTION_FIELD.NAME]: 'question-name',
};
const HINT_ID = 'question-name-hint';
const ERROR_ID = 'question-error';
const NAME_AUTOCOMPLETE = 'nickname';

export interface QuestionFormLabels {
  form: string;
  text: string;
  placeholder: string;
  name: string;
  namePlaceholder: string;
  nameHint: string;
  submit: string;
}

export interface QuestionFormProps {
  labels: QuestionFormLabels;
  text: string;
  name: string;
  errorMessage: string | null;
  errorField: QuestionField | null;
  isSubmitting: boolean;
  isSubmitBlocked: boolean;
  turnstile: ReactNode;
  onTextChange: (text: string) => void;
  onNameChange: (name: string) => void;
  onSubmit: () => void;
}

export const QuestionForm = ({
  labels,
  text,
  name,
  errorMessage,
  errorField,
  isSubmitting,
  isSubmitBlocked,
  turnstile,
  onTextChange,
  onNameChange,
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
        <div className="flex flex-col gap-2.5">
          <TextField
            id={FIELD_ID[QUESTION_FIELD.NAME]}
            label={labels.name}
            placeholder={labels.namePlaceholder}
            value={name}
            autoComplete={NAME_AUTOCOMPLETE}
            aria-invalid={isErrorAt(QUESTION_FIELD.NAME)}
            aria-describedby={isErrorAt(QUESTION_FIELD.NAME) ? `${HINT_ID} ${ERROR_ID}` : HINT_ID}
            onChange={(event) => {
              onNameChange(event.target.value);
            }}
          />
          <p id={HINT_ID} className="m-0 text-small text-muted">
            {labels.nameHint}
          </p>
          {errorAt(QUESTION_FIELD.NAME)}
        </div>
        {turnstile}
        {errorAt(null)}
        <Button type="submit" disabled={isSubmitting || isSubmitBlocked} aria-busy={isSubmitting}>
          {labels.submit}
        </Button>
      </form>
    </Panel>
  );
};
