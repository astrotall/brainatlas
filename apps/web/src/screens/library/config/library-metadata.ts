import '@/entities/library';
import { ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { byLocale, pageMetadata } from '@/shared/lib';

export const libraryMetadata = byLocale((locale) => {
  const t = i18n.getFixedT(locale, 'library');
  return pageMetadata({
    title: t('page.meta.title'),
    description: t('page.meta.description'),
    path: ROUTE.LIBRARY,
    locale,
  });
});
