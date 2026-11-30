'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { LOCALE, STORAGE_KEY } from '@/shared/config';
import type { Locale } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { writeStoredString } from '@/shared/lib';
import { SegmentedControl } from '@/shared/ui';
import type { SegmentedOption } from '@/shared/ui';
import { switchLocaleHref } from '../lib/switch-locale-href';
import { Flag } from './flag';

const goTo = (locale: Locale): void => {
  writeStoredString(STORAGE_KEY.LANGUAGE, locale);
  window.location.assign(switchLocaleHref(window.location, locale));
};

export const LanguageSwitch = (): ReactNode => {
  const { t } = useTranslation('common');
  const locale = useLocale();

  const options: readonly SegmentedOption<Locale>[] = [
    { value: LOCALE.RU, label: <Flag locale={LOCALE.RU} />, ariaLabel: t('language.ru') },
    { value: LOCALE.EN, label: <Flag locale={LOCALE.EN} />, ariaLabel: t('language.en') },
  ];

  return (
    <SegmentedControl
      label={t('language.label')}
      options={options}
      value={locale}
      onChange={(next) => {
        if (next !== locale) {
          goTo(next);
        }
      }}
    />
  );
};
