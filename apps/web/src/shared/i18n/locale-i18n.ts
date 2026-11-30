import type { i18n as I18n } from 'i18next';
import type { Locale } from '@/shared/config';
import { i18n } from './i18n';

const instances = new Map<Locale, I18n>();

export const i18nFor = (locale: Locale): I18n => {
  const cached = instances.get(locale);
  if (cached !== undefined) {
    return cached;
  }
  const instance = i18n.cloneInstance({ lng: locale });
  instances.set(locale, instance);
  return instance;
};
