import '@/features/take-quiz';
import { ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { byLocale, pageMetadata } from '@/shared/lib';

export const quizMetadata = byLocale((locale) => {
  const t = i18n.getFixedT(locale, 'quiz');
  return pageMetadata({
    title: t('meta.title'),
    description: t('meta.description'),
    path: ROUTE.KIRA,
    locale,
  });
});
