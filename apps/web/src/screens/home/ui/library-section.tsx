'use client';

import '../config/home-translations';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SECTION_ID } from '@/shared/config';
import { Section, SectionHeading } from '@/shared/ui';
import { LIBRARY_GROUPS } from '../config/home-content';
import { ResourceGroup } from './resource-group';
import type { ResourceLink } from './resource-group';

export const LibrarySection = (): ReactNode => {
  const { t } = useTranslation('home');

  return (
    <Section id={SECTION_ID.RESOURCES}>
      <SectionHeading title={t('library.title')} intro={t('library.intro')} />
      <div className="grid gap-14 md:grid-cols-2">
        {LIBRARY_GROUPS.map((group) => {
          const links: ResourceLink[] = group.links.map((link) => {
            const description = t(`library.links.${link.id}.description`, { defaultValue: '' });
            return {
              id: link.id,
              href: link.href,
              label: t(`library.links.${link.id}.label`),
              ...(description === '' ? {} : { description }),
            };
          });
          return (
            <ResourceGroup
              key={group.id}
              title={t(`library.groups.${group.id}.title`)}
              tag={t(`library.groups.${group.id}.tag`)}
              links={links}
            />
          );
        })}
      </div>
      <p className="m-0 max-w-heading text-small text-muted">{t('library.note')}</p>
    </Section>
  );
};
