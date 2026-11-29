import type { ReactNode } from 'react';
import { Button, Panel, StarRatingInput, TextArea } from '@/shared/ui';

const TEXT_FIELD_ID = 'review-text';
const ERROR_ID = 'review-error';

export interface ReviewFormLabels {
  form: string;
  rating: string;
  text: string;
  placeholder: string;
  submit: string;
  getStarLabel: (star: number) => string;
}

export interface ReviewFormProps {
  labels: ReviewFormLabels;
  rating: number;
  text: string;
  errorMessage: string | null;
  isSubmitting: boolean;
  isSubmitBlocked: boolean;
  turnstile: ReactNode;
  onRatingChange: (rating: number) => void;
  onTextChange: (text: string) => void;
  onSubmit: () => void;
}

export const ReviewForm = ({
  labels,
  rating,
  text,
  errorMessage,
  isSubmitting,
  isSubmitBlocked,
  turnstile,
  onRatingChange,
  onTextChange,
  onSubmit,
}: ReviewFormProps): ReactNode => {
  const hasError = errorMessage !== null;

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
        <TextArea
          id={TEXT_FIELD_ID}
          label={labels.text}
          placeholder={labels.placeholder}
          value={text}
          aria-invalid={hasError}
          {...(hasError ? { 'aria-describedby': ERROR_ID } : {})}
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
