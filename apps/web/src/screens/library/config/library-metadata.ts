import '@/entities/library';
import type { Metadata } from 'next';
import { DEFAULT_LOCALE, ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { pageMetadata } from '@/shared/lib';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'library');

export const libraryMetadata: Metadata = pageMetadata({
  title: t('page.meta.title'),
  description: t('page.meta.description'),
  path: ROUTE.LIBRARY,
});
