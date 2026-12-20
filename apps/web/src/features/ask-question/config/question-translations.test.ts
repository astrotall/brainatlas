import { describe, expect, it } from 'vitest';
import { LOCALE } from '@/shared/config';
import { i18n, NAMESPACE, translationKeys } from '@/shared/i18n';
import { QUESTION_TRANSLATIONS } from './question-translations';

describe('question translations', () => {
  it('has the same keys in ru and en', () => {
    expect(translationKeys(QUESTION_TRANSLATIONS[LOCALE.EN])).toEqual(
      translationKeys(QUESTION_TRANSLATIONS[LOCALE.RU]),
    );
  });

  it('is registered with i18n once the slice is loaded', () => {
    expect(i18n.hasResourceBundle(LOCALE.RU, NAMESPACE.QUESTION)).toBe(true);
    expect(i18n.hasResourceBundle(LOCALE.EN, NAMESPACE.QUESTION)).toBe(true);
  });
});
