import type { ReactNode } from 'react';
import { Button, Panel, StarRatingInput, TextArea, TextField } from '@/shared/ui';
import { REVIEW_FIELD } from './error-message';
import type { ReviewField } from './error-message';

const NAME_FIELD_ID = 'review-name';
const TEXT_FIELD_ID = 'review-text';
const NAME_AUTOCOMPLETE = 'name';
const ERROR_ID = 'review-error';

export interface ReviewFormLabels {
  form: string;
  rating: string;
  name: string;
  namePlaceholder: string;
  text: string;
  placeholder: string;
  submit: string;
  getStarLabel: (star: number) => string;
}

export interface ReviewFormProps {
  labels: ReviewFormLabels;
  rating: number;
  name: string;
  text: string;
  errorMessage: string | null;
  errorField: ReviewField | null;
  isSubmitting: boolean;
  isSubmitBlocked: boolean;
  turnstile: ReactNode;
  onRatingChange: (rating: number) => void;
  onNameChange: (name: string) => void;
  onTextChange: (text: string) => void;
  onSubmit: () => void;
}

export const ReviewForm = ({
  labels,
  rating,
  name,
  text,
  errorMessage,
  errorField,
  isSubmitting,
  isSubmitBlocked,
  turnstile,
  onRatingChange,
  onNameChange,
  onTextChange,
  onSubmit,
}: ReviewFormProps): ReactNode => {
  const hasError = errorMessage !== null;
  const describedBy = (field: ReviewField): { 'aria-describedby'?: string } =>
    hasError && errorField === field ? { 'aria-describedby': ERROR_ID } : {};

  return (
    <Panel>
      <form aria-label={labels.form} noValidate action={onSubmit} className="flex flex-col gap-6">
        <div className="flex flex-col gap-2.5">
          <span className="text-small font-bold">{labels.rating}</span>
          <StarRatingInput
            label={labels.rating}
            value={rating}
            getStarLabel={labels.getStarLabel}
            onChange={onRatingChange}
          />
        </div>
        <TextField
          id={NAME_FIELD_ID}
          label={labels.name}
          placeholder={labels.namePlaceholder}
          value={name}
          required
          autoComplete={NAME_AUTOCOMPLETE}
          aria-invalid={hasError && errorField === REVIEW_FIELD.NAME}
          {...describedBy(REVIEW_FIELD.NAME)}
          onChange={(event) => {
            onNameChange(event.target.value);
          }}
        />
        <TextArea
          id={TEXT_FIELD_ID}
          label={labels.text}
          placeholder={labels.placeholder}
          value={text}
          aria-invalid={hasError && errorField === REVIEW_FIELD.TEXT}
          {...describedBy(REVIEW_FIELD.TEXT)}
          onChange={(event) => {
            onTextChange(event.target.value);
          }}
        />
        {turnstile}
        {hasError ? (
          <p id={ERROR_ID} role="alert" className="m-0 text-small font-semibold text-brand-red">
            {errorMessage}
          </p>
        ) : null}
        <Button type="submit" disabled={isSubmitting || isSubmitBlocked} aria-busy={isSubmitting}>
          {labels.submit}
        </Button>
      </form>
    </Panel>
  );
};
