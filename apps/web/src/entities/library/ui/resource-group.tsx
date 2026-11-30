import type { ReactNode } from 'react';
import { TextLink } from '@/shared/ui';

export interface ResourceLink {
  id: string;
  label: string;
  href: string;
  description?: string;
  kind?: string;
}

export interface ResourceGroupProps {
  title: string;
  tag: string;
  links: readonly ResourceLink[];
}

export const ResourceGroup = ({ title, tag, links }: ResourceGroupProps): ReactNode => (
  <section className="flex min-w-0 flex-col gap-1.5">
    <div className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1 border-b border-line pb-3.5">
      <h3 className="m-0 text-heading font-extrabold tracking-heading">{title}</h3>
      <span className="text-fine font-bold text-muted">{tag}</span>
    </div>
    <ul className="m-0 flex list-none flex-col p-0">
      {links.map((link) => (
        <li key={link.id} className="border-b border-line py-3">
          <TextLink href={link.href} isExternal className="flex-wrap">
            {link.label}
          </TextLink>
          {link.kind === undefined ? null : (
            <>
              {' '}
              <span className="text-fine font-bold text-muted">· {link.kind}</span>
            </>
          )}
          {link.description === undefined ? null : (
            <p className="m-0 text-small text-muted">{link.description}</p>
          )}
        </li>
      ))}
    </ul>
  </section>
);
