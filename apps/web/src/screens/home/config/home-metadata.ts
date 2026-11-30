import './home-translations';
import { ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { byLocale, pageMetadata } from '@/shared/lib';

export const homeMetadata = byLocale((locale) => {
  const t = i18n.getFixedT(locale, 'home');
  return pageMetadata({
    title: t('meta.title'),
    description: t('meta.description'),
    path: ROUTE.ROOT,
    locale,
  });
});
