import { describe, expect, it } from 'vitest';
import { LOCALE } from '@/shared/config';
import { i18n, NAMESPACE, translationKeys } from '@/shared/i18n';
import { LIBRARY_GROUPS, SOURCE_KIND } from './library-sources';
import { LIBRARY_TRANSLATIONS } from './library-translations';

describe('library translations', () => {
  it('has the same keys in ru and en', () => {
    expect(translationKeys(LIBRARY_TRANSLATIONS[LOCALE.EN])).toEqual(
      translationKeys(LIBRARY_TRANSLATIONS[LOCALE.RU]),
    );
  });

  it('is registered with i18n once the slice is loaded', () => {
    expect(i18n.hasResourceBundle(LOCALE.RU, NAMESPACE.LIBRARY)).toBe(true);
    expect(i18n.hasResourceBundle(LOCALE.EN, NAMESPACE.LIBRARY)).toBe(true);
  });

  it('has a label and a description for every source, and nothing extra', () => {
    const ids = LIBRARY_GROUPS.flatMap((group) => group.sources.map((source) => source.id));
    const { sources, kinds } = LIBRARY_TRANSLATIONS[LOCALE.RU];

    expect(Object.keys(sources).toSorted()).toEqual(ids.toSorted());
    Object.values(sources).forEach((source) => {
      expect(source.label.trim()).not.toBe('');
      expect(source.description.trim()).not.toBe('');
    });
    expect(Object.keys(kinds).toSorted()).toEqual(Object.values(SOURCE_KIND).toSorted());
  });

  it('has no source id twice and three picks in every group', () => {
    const ids = LIBRARY_GROUPS.flatMap((group) => group.sources.map((source) => source.id));

    expect(new Set(ids).size).toBe(ids.length);
    LIBRARY_GROUPS.forEach((group) => {
      expect(group.sources.filter((source) => source.isFeatured === true)).toHaveLength(3);
    });
  });

  it('links only to https addresses', () => {
    LIBRARY_GROUPS.flatMap((group) => group.sources).forEach((source) => {
      expect(new URL(source.href).protocol).toBe('https:');
    });
  });
});
