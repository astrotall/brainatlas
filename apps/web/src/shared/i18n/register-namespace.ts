import { LOCALES } from '@/shared/config';
import { i18n } from './i18n';
import type { PageBundles, PageNamespace } from './resources';

export const registerNamespace = (namespace: PageNamespace, bundles: PageBundles): void => {
  LOCALES.forEach((locale) => {
    if (!i18n.hasResourceBundle(locale, namespace)) {
      i18n.addResourceBundle(locale, namespace, bundles[locale]);
    }
  });
};
