import type { ReactNode } from 'react';
import { BRAND_COLOR } from '@/shared/config';
import type { BrandColor } from '@/shared/config';
import { classNames } from '@/shared/lib';
import { TextLink } from '@/shared/ui';

export interface ResourceLink {
  id: string;
  label: string;
  href: string;
  description?: string;
  kind?: string;
}

export type ResourceGroupHeading = 'h2' | 'h3';

export interface ResourceGroupProps {
  heading?: ResourceGroupHeading;
  title: string;
  tag: string;
  color: BrandColor;
  links: readonly ResourceLink[];
}

interface ColorClasses {
  text: string;
  dot: string;
  decoration: string;
}

const COLOR_CLASSES: Readonly<Record<BrandColor, ColorClasses>> = {
  [BRAND_COLOR.RED]: {
    text: 'text-brand-red',
    dot: 'bg-brand-red',
    decoration: 'decoration-brand-red',
  },
  [BRAND_COLOR.AMBER]: {
    text: 'text-brand-amber',
    dot: 'bg-brand-amber',
    decoration: 'decoration-brand-amber',
  },
  [BRAND_COLOR.GREEN]: {
    text: 'text-brand-green',
    dot: 'bg-brand-green',
    decoration: 'decoration-brand-green',
  },
  [BRAND_COLOR.BLUE]: {
    text: 'text-brand-blue',
    dot: 'bg-brand-blue',
    decoration: 'decoration-brand-blue',
  },
  [BRAND_COLOR.VIOLET]: {
    text: 'text-brand-violet',
    dot: 'bg-brand-violet',
    decoration: 'decoration-brand-violet',
  },
  [BRAND_COLOR.TERRACOTTA]: {
    text: 'text-brand-terracotta',
    dot: 'bg-brand-terracotta',
    decoration: 'decoration-brand-terracotta',
  },
  [BRAND_COLOR.INDIGO]: {
    text: 'text-brand-indigo',
    dot: 'bg-brand-indigo',
    decoration: 'decoration-brand-indigo',
  },
};

export const ResourceGroup = ({
  heading: Heading = 'h3',
  title,
  tag,
  color,
  links,
}: ResourceGroupProps): ReactNode => {
  const colors = COLOR_CLASSES[color];

  return (
    <section className="flex min-w-0 flex-col gap-1.5">
      <div className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1 border-b border-line pb-3.5">
        <Heading
          className={classNames('m-0 text-heading font-extrabold tracking-heading', colors.text)}
        >
          {title}
        </Heading>
        <span className={classNames('text-fine font-bold', colors.text)}>{tag}</span>
      </div>
      <ul className="m-0 flex list-none flex-col p-0">
        {links.map((link) => (
          <li key={link.id} className="flex gap-3 border-b border-line py-3">
            <span
              aria-hidden="true"
              className={classNames('mt-4.5 h-2 w-2 flex-none rounded-full', colors.dot)}
            />
            <div className="min-w-0">
              <TextLink
                href={link.href}
                isExternal
                className={classNames('flex-wrap decoration-2', colors.decoration)}
              >
                {link.label}
              </TextLink>
              {link.kind === undefined ? null : (
                <>
                  {' '}
                  <span className={classNames('text-fine font-bold', colors.text)}>
                    · {link.kind}
                  </span>
                </>
              )}
              {link.description === undefined ? null : (
                <p className="m-0 text-small text-muted">{link.description}</p>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
};
