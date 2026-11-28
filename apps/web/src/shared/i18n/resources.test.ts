import { describe, expect, it } from 'vitest';
import { LOCALE, LOCALES } from '@/shared/config';
import { i18n } from './i18n';
import { NAMESPACE, resources } from './resources';

const PLURAL_SUFFIX = /_(zero|one|two|few|many|other)$/;

const keyPaths = (value: unknown, prefix = ''): string[] => {
  if (typeof value !== 'object' || value === null) {
    return [prefix.replace(PLURAL_SUFFIX, '')];
  }
  return Object.entries(value).flatMap(([key, child]) =>
    keyPaths(child, prefix === '' ? key : `${prefix}.${key}`),
  );
};

const uniqueSorted = (paths: string[]): string[] => [...new Set(paths)].sort();

describe('locale resources', () => {
  it.each(Object.values(NAMESPACE))('has the same keys in every locale for %s', (namespace) => {
    const [reference, ...others] = LOCALES.map((locale) =>
      uniqueSorted(keyPaths(resources[locale][namespace])),
    );

    others.forEach((paths) => {
      expect(paths).toEqual(reference);
    });
  });

  it.each([
    [LOCALE.RU, 1, '1 из 5'],
    [LOCALE.RU, 3, '3 из 5'],
    [LOCALE.EN, 1, '1 of 5'],
    [LOCALE.EN, 5, '5 of 5'],
  ] as const)('pluralises the rating in %s for %i', (locale, count, expected) => {
    expect(i18n.getFixedT(locale)('rating.value', { count })).toBe(expected);
  });

  it('falls back to Russian for a key missing in English', () => {
    expect(i18n.getFixedT(LOCALE.EN)('brand.name')).toBe(resources[LOCALE.RU].common.brand.name);
  });
});
