import { LOCALES } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import type { LibrarySource } from '../config/library-sources';
import '../config/library-translations';

const cache = new Map<string, string>();

const hostOf = (href: string): string => {
  try {
    return new URL(href).hostname;
  } catch {
    return '';
  }
};

const build = (source: LibrarySource): string =>
  [
    ...LOCALES.flatMap((locale) => {
      const t = i18n.getFixedT(locale, 'library');
      return [
        t(`sources.${source.id}.label`),
        t(`sources.${source.id}.description`),
        t(`kinds.${source.kind}`),
      ];
    }),
    hostOf(source.href),
  ]
    .join(' ')
    .toLocaleLowerCase();

export const sourceSearchText = (source: LibrarySource): string => {
  const cached = cache.get(source.id);
  if (cached !== undefined) {
    return cached;
  }
  const text = build(source);
  cache.set(source.id, text);
  return text;
};
