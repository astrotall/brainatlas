import { describe, expect, it } from 'vitest';
import { LOCALE } from '@/shared/config';
import { i18n, NAMESPACE, translationKeys } from '@/shared/i18n';
import { WORKBOOK_TRANSLATIONS } from './workbook-translations';

describe('workbook translations', () => {
  it('has the same keys in ru and en', () => {
    expect(translationKeys(WORKBOOK_TRANSLATIONS[LOCALE.EN])).toEqual(
      translationKeys(WORKBOOK_TRANSLATIONS[LOCALE.RU]),
    );
  });

  it('is registered with i18n once the slice is loaded', () => {
    expect(i18n.hasResourceBundle(LOCALE.RU, NAMESPACE.WORKBOOK)).toBe(true);
    expect(i18n.hasResourceBundle(LOCALE.EN, NAMESPACE.WORKBOOK)).toBe(true);
  });
});
