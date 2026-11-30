'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import {
  featuredLibrary,
  LIBRARY_GROUP_COLOR,
  LIBRARY_GROUPS,
  ResourceGroup,
  useSourceLinks,
} from '@/entities/library';
import { localePath, ROUTE } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { BUTTON_VARIANT, ButtonLink, SectionHeading } from '@/shared/ui';

const FEATURED_GROUPS = featuredLibrary(LIBRARY_GROUPS);

export const LibraryBody = (): ReactNode => {
  const { t } = useTranslation('library');
  const locale = useLocale();
  const toLinks = useSourceLinks();

  return (
    <>
      <SectionHeading title={t('section.title')} intro={t('section.intro')} />
      <div className="grid gap-14 md:grid-cols-2">
        {FEATURED_GROUPS.map((group) => (
          <ResourceGroup
            key={group.id}
            title={t(`groups.${group.id}.title`)}
            tag={t(`groups.${group.id}.tag`)}
            color={LIBRARY_GROUP_COLOR[group.id]}
            links={toLinks(group.sources)}
          />
        ))}
      </div>
      <ButtonLink
        href={localePath(ROUTE.LIBRARY, locale)}
        variant={BUTTON_VARIANT.OUTLINE}
        className="self-start"
      >
        {t('section.all')}
      </ButtonLink>
    </>
  );
};
