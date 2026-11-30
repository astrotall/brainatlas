import { ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { byLocale, pageMetadata } from '@/shared/lib';

export const licensesMetadata = byLocale((locale) => {
  const t = i18n.getFixedT(locale, 'licenses');
  return pageMetadata({
    title: t('meta.title'),
    description: t('meta.description'),
    path: ROUTE.LICENSES,
    locale,
  });
});
