import '@/entities/workbook';
import { ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { byLocale, pageMetadata } from '@/shared/lib';

export const workbookMetadata = byLocale((locale) => {
  const t = i18n.getFixedT(locale, 'workbook');
  return pageMetadata({
    title: t('meta.title'),
    description: t('meta.description'),
    path: ROUTE.WORKBOOK,
    locale,
  });
});
