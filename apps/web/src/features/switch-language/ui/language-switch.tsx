'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { LOCALE } from '@/shared/config';
import type { Locale } from '@/shared/config';
import { classNames } from '@/shared/lib';
import { SegmentedControl } from '@/shared/ui';
import type { SegmentedOption } from '@/shared/ui';
import { useLanguageStore } from '../model/language-store';

export const LanguageSwitch = (): ReactNode => {
  const { t } = useTranslation('common');
  const locale = useLanguageStore((state) => state.locale);
  const hasHydrated = useLanguageStore((state) => state.hasHydrated);
  const setLocale = useLanguageStore((state) => state.setLocale);

  const options: readonly SegmentedOption<Locale>[] = [
    { value: LOCALE.RU, label: t('language.ruShort'), ariaLabel: t('language.ru') },
    { value: LOCALE.EN, label: t('language.enShort'), ariaLabel: t('language.en') },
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
