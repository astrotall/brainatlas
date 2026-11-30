import { describe, expect, it } from 'vitest';
import { DEFAULT_LOCALE, LOCALE, LOCALES } from '@/shared/config';
import { i18n } from './i18n';
import { i18nFor } from './locale-i18n';

describe('i18nFor', () => {
  it.each(LOCALES)('gives one fixed %s instance per language', (locale) => {
    expect(i18nFor(locale)).toBe(i18nFor(locale));
    expect(i18nFor(locale).language).toBe(locale);
  });

  it('translates each page in its own language without touching the shared instance', () => {
    expect(i18nFor(LOCALE.EN).t('common:scrollToTop')).toBe(
      i18n.getFixedT(LOCALE.EN, 'common')('scrollToTop'),
    );
    expect(i18nFor(LOCALE.RU).t('common:scrollToTop')).toBe(
      i18n.getFixedT(LOCALE.RU, 'common')('scrollToTop'),
    );
    expect(i18n.language).toBe(DEFAULT_LOCALE);
  });
});
