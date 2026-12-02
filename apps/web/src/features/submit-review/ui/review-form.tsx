import type { ReactNode } from 'react';
import { Button, Panel, StarRatingInput, TextArea, TextField } from '@/shared/ui';
import { useErrorFocus } from '../model/use-error-focus';
import { REVIEW_FIELD } from './error-message';
import type { ReviewField } from './error-message';

const FIELD_ID: Readonly<Record<ReviewField, string>> = {
  [REVIEW_FIELD.RATING]: 'review-rating',
  [REVIEW_FIELD.NAME]: 'review-name',
  [REVIEW_FIELD.TEXT]: 'review-text',
};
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
  const describedBy = (field: ReviewField): string | undefined =>
    hasError && errorField === field ? ERROR_ID : undefined;
  const errorAt = (field: ReviewField | null): ReactNode =>
    hasError && errorField === field ? (
      <p id={ERROR_ID} role="alert" className="m-0 text-small font-semibold text-brand-red">
        {errorMessage}
      </p>
    ) : null;

  useErrorFocus(errorField === null ? null : FIELD_ID[errorField], isSubmitting);

  return (
    <Panel>
      <form aria-label={labels.form} noValidate action={onSubmit} className="flex flex-col gap-6">
        <div className="flex flex-col gap-2.5">
          <span className="text-small font-bold">{labels.rating}</span>
          <StarRatingInput
            id={FIELD_ID[REVIEW_FIELD.RATING]}
            describedBy={describedBy(REVIEW_FIELD.RATING)}
            label={labels.rating}
            value={rating}
            getStarLabel={labels.getStarLabel}
            onChange={onRatingChange}
          />
          {errorAt(REVIEW_FIELD.RATING)}
        </div>
        <div className="flex flex-col gap-2.5">
          <TextField
            id={FIELD_ID[REVIEW_FIELD.NAME]}
            label={labels.name}
            placeholder={labels.namePlaceholder}
            value={name}
            required
            autoComplete={NAME_AUTOCOMPLETE}
            aria-invalid={hasError && errorField === REVIEW_FIELD.NAME}
            aria-describedby={describedBy(REVIEW_FIELD.NAME)}
            onChange={(event) => {
              onNameChange(event.target.value);
            }}
          />
          {errorAt(REVIEW_FIELD.NAME)}
        </div>
        <div className="flex flex-col gap-2.5">
          <TextArea
            id={FIELD_ID[REVIEW_FIELD.TEXT]}
            label={labels.text}
            placeholder={labels.placeholder}
            value={text}
            aria-invalid={hasError && errorField === REVIEW_FIELD.TEXT}
            aria-describedby={describedBy(REVIEW_FIELD.TEXT)}
            onChange={(event) => {
              onTextChange(event.target.value);
            }}
          />
          {errorAt(REVIEW_FIELD.TEXT)}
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
