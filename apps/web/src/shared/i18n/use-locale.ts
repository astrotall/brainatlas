'use client';

import { useTranslation } from 'react-i18next';
import { toLocale } from '@/shared/config';
import type { Locale } from '@/shared/config';

export const useLocale = (): Locale => toLocale(useTranslation().i18n.language);
