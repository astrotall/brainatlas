import type { ReactNode } from 'react';
import { classNames, formatOrdinal } from '@/shared/lib';
import type { Topic } from '../model/topic';

export interface TopicListProps {
  label: string;
  count?: string;
  topics: readonly Topic[];
  selectedId: string | null;
  onSelect: (topicId: string) => void;
}

export const TopicList = ({
  label,
  count,
  topics,
  selectedId,
  onSelect,
}: TopicListProps): ReactNode => (
  <nav aria-label={label} className="flex min-w-0 flex-col">
    <div className="mb-3 flex items-baseline justify-between gap-3">
      <h2 className="m-0 text-heading font-extrabold tracking-heading">{label}</h2>
      {count === undefined ? null : (
        <span aria-live="polite" className="text-small text-muted">
          {count}
        </span>
      )}
    </div>
    {topics.map((topic, index) => {
      const isSelected = topic.id === selectedId;
      return (
        <button
          key={topic.id}
          type="button"
          aria-current={isSelected ? 'true' : undefined}
          onClick={() => {
            onSelect(topic.id);
          }}
          className={classNames(
            'flex min-h-14 cursor-pointer items-baseline gap-4 border-0 border-t border-line bg-transparent py-3.5 text-left text-body hover:text-ink',
            isSelected ? 'font-bold text-ink' : 'font-medium text-muted',
          )}
        >
          <span aria-hidden="true" className="w-6 flex-none text-small text-muted">
            {formatOrdinal(index)}
          </span>
          <span className="flex flex-col">
            <span>{topic.title}</span>
            {topic.caption === undefined ? null : (
              <>
                {' '}
                <span className="text-fine font-medium text-muted">{topic.caption}</span>
              </>
            )}
          </span>
        </button>
      );
    })}
  </nav>
);
