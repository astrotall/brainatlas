'use client';

import { useTranslation } from 'react-i18next';
import type { LibrarySource } from '../config/library-sources';
import '../config/library-translations';
import type { ResourceLink } from './resource-group';

export const useSourceLinks = (): ((sources: readonly LibrarySource[]) => ResourceLink[]) => {
  const { t } = useTranslation('library');
  return (sources) =>
    sources.map((source) => ({
      id: source.id,
      href: source.href,
      label: t(`sources.${source.id}.label`),
      description: t(`sources.${source.id}.description`),
      kind: t(`kinds.${source.kind}`),
    }));
};
