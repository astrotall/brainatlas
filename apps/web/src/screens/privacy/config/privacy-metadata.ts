import './privacy-translations';
import { ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { byLocale, pageMetadata } from '@/shared/lib';

export const privacyMetadata = byLocale((locale) => {
  const t = i18n.getFixedT(locale, 'privacy');
  return pageMetadata({
    title: t('meta.title'),
    description: t('meta.description'),
    path: ROUTE.PRIVACY,
    locale,
  });
});
