import { describe, expect, it } from 'vitest';
import { LOCALE, LOCALES } from '@/shared/config';
import { i18n } from './i18n';
import { registerNamespace } from './register-namespace';
import { NAMESPACE, PAGE_NAMESPACES, resources } from './resources';

const FIRST = { [LOCALE.RU]: { probe: 'первый' }, [LOCALE.EN]: { probe: 'first' } };
const SECOND = { [LOCALE.RU]: { probe: 'второй' }, [LOCALE.EN]: { probe: 'second' } };

describe('page namespaces', () => {
  it('keeps every page namespace out of the bundle all pages load', () => {
    PAGE_NAMESPACES.forEach((namespace) => {
      LOCALES.forEach((locale) => {
        expect(resources[locale]).not.toHaveProperty(namespace);
      });
    });
  });

  it('registers a page namespace in every locale and keeps the first registration', () => {
    registerNamespace(NAMESPACE.QUIZ, FIRST);
    registerNamespace(NAMESPACE.QUIZ, SECOND);

    expect(i18n.getResource(LOCALE.RU, NAMESPACE.QUIZ, 'probe')).toBe('первый');
    expect(i18n.getResource(LOCALE.EN, NAMESPACE.QUIZ, 'probe')).toBe('first');
  });
});
