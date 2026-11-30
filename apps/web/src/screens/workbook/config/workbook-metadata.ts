import '@/entities/workbook';
import type { Metadata } from 'next';
import { DEFAULT_LOCALE, ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { pageMetadata } from '@/shared/lib';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'workbook');

export const workbookMetadata: Metadata = pageMetadata({
  title: t('meta.title'),
  description: t('meta.description'),
  path: ROUTE.WORKBOOK,
});
