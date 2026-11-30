import './home-translations';
import type { Metadata } from 'next';
import { DEFAULT_LOCALE, ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { pageMetadata } from '@/shared/lib';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'home');

export const homeMetadata: Metadata = pageMetadata({
  title: t('meta.title'),
  description: t('meta.description'),
  path: ROUTE.ROOT,
});
