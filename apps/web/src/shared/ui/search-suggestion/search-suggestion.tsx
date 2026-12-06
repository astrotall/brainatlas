import type { ReactNode } from 'react';

export interface SearchSuggestionProps {
  label: string;
  suggestion: string;
  onApply: (suggestion: string) => void;
}

export const SearchSuggestion = ({
  label,
  suggestion,
  onApply,
}: SearchSuggestionProps): ReactNode => (
  <p className="m-0 text-body text-muted">
    {label}{' '}
    <button
      type="button"
      onClick={() => {
        onApply(suggestion);
      }}
      className="inline-flex min-h-11 cursor-pointer items-center border-0 bg-transparent p-0 font-bold text-ink underline underline-offset-5 hover:no-underline"
    >
      {suggestion}
    </button>
  </p>
);
