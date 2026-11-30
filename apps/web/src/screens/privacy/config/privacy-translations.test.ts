import { describe, expect, it } from 'vitest';
import { LOCALE } from '@/shared/config';
import { i18n, NAMESPACE, translationKeys } from '@/shared/i18n';
import { PRIVACY_SECTIONS } from './privacy-content';
import { PRIVACY_TRANSLATIONS } from './privacy-translations';

describe('privacy translations', () => {
  it('has the same keys in ru and en', () => {
    expect(translationKeys(PRIVACY_TRANSLATIONS[LOCALE.EN])).toEqual(
      translationKeys(PRIVACY_TRANSLATIONS[LOCALE.RU]),
    );
  });

  it('has text for exactly the sections the page shows', () => {
    expect(Object.keys(PRIVACY_TRANSLATIONS[LOCALE.RU].sections)).toEqual([...PRIVACY_SECTIONS]);
  });

  it('is registered with i18n once the slice is loaded', () => {
    expect(i18n.hasResourceBundle(LOCALE.EN, NAMESPACE.PRIVACY)).toBe(true);
  });
});
