'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { LOCALE } from '@/shared/config';
import type { Locale } from '@/shared/config';
import { classNames } from '@/shared/lib';
import { SegmentedControl } from '@/shared/ui';
import type { SegmentedOption } from '@/shared/ui';
import { useLanguageStore } from '../model/language-store';
import { Flag } from './flag';

export const LanguageSwitch = (): ReactNode => {
  const { t } = useTranslation('common');
  const locale = useLanguageStore((state) => state.locale);
  const hasHydrated = useLanguageStore((state) => state.hasHydrated);
  const setLocale = useLanguageStore((state) => state.setLocale);

  const options: readonly SegmentedOption<Locale>[] = [
    { value: LOCALE.RU, label: <Flag locale={LOCALE.RU} />, ariaLabel: t('language.ru') },
    { value: LOCALE.EN, label: <Flag locale={LOCALE.EN} />, ariaLabel: t('language.en') },
  ];

  return (
    <div className={classNames(!hasHydrated && 'invisible')}>
      <SegmentedControl
        label={t('language.label')}
        options={options}
        value={locale}
        onChange={setLocale}
      />
    </div>
  );
};
