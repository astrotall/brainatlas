import '@/features/ask-question';
import { ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { byLocale, pageMetadata } from '@/shared/lib';

export const psychologistMetadata = byLocale((locale) => {
  const t = i18n.getFixedT(locale, 'question');
  return pageMetadata({
    title: t('meta.title'),
    description: t('meta.description'),
    path: ROUTE.PSYCHOLOGIST,
    locale,
  });
});
