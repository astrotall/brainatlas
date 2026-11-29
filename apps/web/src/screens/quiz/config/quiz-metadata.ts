import type { Metadata } from 'next';
import { DEFAULT_LOCALE } from '@/shared/config';
import { i18n } from '@/shared/i18n';

export const quizMetadata: Metadata = {
  title: i18n.getFixedT(DEFAULT_LOCALE, 'quiz')('meta.title'),
};
