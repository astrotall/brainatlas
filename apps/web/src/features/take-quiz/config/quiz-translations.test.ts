import { describe, expect, it } from 'vitest';
import { LOCALE } from '@/shared/config';
import { i18n, NAMESPACE, translationKeys } from '@/shared/i18n';
import { QUIZ_TRANSLATIONS } from './quiz-translations';

describe('quiz translations', () => {
  it('has the same keys in ru and en', () => {
    expect(translationKeys(QUIZ_TRANSLATIONS[LOCALE.EN])).toEqual(
      translationKeys(QUIZ_TRANSLATIONS[LOCALE.RU]),
    );
  });

  it('is registered with i18n once the slice is loaded', () => {
    expect(i18n.hasResourceBundle(LOCALE.RU, NAMESPACE.QUIZ)).toBe(true);
    expect(i18n.hasResourceBundle(LOCALE.EN, NAMESPACE.QUIZ)).toBe(true);
  });
});
