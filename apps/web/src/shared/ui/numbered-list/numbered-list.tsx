import type { ReactNode } from 'react';
import { classNames, formatOrdinal } from '@/shared/lib';
import { TEXT_LINK_UNDERLINE, TextLink } from '../text-link/text-link';

export const NUMBERED_LIST_LAYOUT = {
  ROWS: 'rows',
  STEPS: 'steps',
} as const;

export type NumberedListLayout = (typeof NUMBERED_LIST_LAYOUT)[keyof typeof NUMBERED_LIST_LAYOUT];

export interface NumberedItemLink {
  href: string;
  label: string;
}

export interface NumberedItem {
  id: string;
  title: string;
  text: string;
  link?: NumberedItemLink;
}

export interface NumberedListProps {
  items: readonly NumberedItem[];
  layout?: NumberedListLayout;
}

export const NumberedList = ({
  items,
  layout = NUMBERED_LIST_LAYOUT.ROWS,
}: NumberedListProps): ReactNode => {
  const isSteps = layout === NUMBERED_LIST_LAYOUT.STEPS;

  return (
    <ol
      className={classNames(
        'm-0 grid list-none p-0',
        isSteps ? 'gap-x-8 md:grid-cols-4' : 'gap-x-14 md:grid-cols-2',
      )}
    >
      {items.map((item, index) => (
        <li
          key={item.id}
          className={classNames(
            'relative flex border-t border-line',
            isSteps ? 'flex-col gap-2.5 py-6' : 'gap-5 py-7',
          )}
        >
          <span
            aria-hidden="true"
            className={classNames('text-small font-bold text-muted', !isSteps && 'w-7 flex-none')}
          >
            {formatOrdinal(index)}
          </span>
          <div className="flex min-w-0 flex-col gap-2">
            <h3
              className={classNames(
                'm-0 font-extrabold tracking-heading',
                isSteps ? 'text-heading-md' : 'text-heading',
              )}
            >
              {item.title}
            </h3>
            <p className="m-0 text-body text-muted">{item.text}</p>
            {item.link === undefined ? null : (
              <TextLink
                href={item.link.href}
                underline={TEXT_LINK_UNDERLINE.ALWAYS}
                className="self-start after:absolute after:inset-0"
              >
                <span>
                  {item.link.label}
                  <span className="sr-only">: {item.title}</span> <span aria-hidden="true">→</span>
                </span>
              </TextLink>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
};
