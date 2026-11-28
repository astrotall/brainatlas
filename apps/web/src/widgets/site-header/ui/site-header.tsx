'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { LanguageSwitch } from '@/features/switch-language';
import { ThemeToggle } from '@/features/switch-theme';
import { classNames } from '@/shared/lib';
import { Logo } from '@/shared/ui';
import { buildNavItems, homeHref } from '../config/nav-items';
import type { NavKey } from '../config/nav-items';

export interface SiteHeaderProps {
  isHome?: boolean;
  activeItem?: NavKey;
}

export const SiteHeader = ({ isHome = false, activeItem }: SiteHeaderProps): ReactNode => {
  const { t } = useTranslation(['header', 'common']);

  return (
    <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line bg-page px-5 py-3 text-ink md:px-12">
      <Logo
        href={homeHref(isHome)}
        name={t('common:brand.name')}
        tagline={t('common:brand.tagline')}
        label={t('header:home')}
      />
      <nav
        aria-label={t('header:nav.label')}
        className="order-last flex basis-full gap-6 overflow-x-auto md:order-none md:basis-auto md:gap-8"
      >
        {buildNavItems(isHome).map((item) => {
          const isActive = item.key === activeItem;
          return (
            <a
              key={item.key}
              href={item.href}
              aria-current={isActive ? 'page' : undefined}
              className={classNames(
                'flex min-h-11 items-center text-nav font-semibold whitespace-nowrap hover:text-ink',
                isActive ? 'text-ink' : 'text-muted',
              )}
            >
              {t(`header:nav.${item.key}`)}
            </a>
          );
        })}
      </nav>
      <div className="flex items-center gap-2">
        <LanguageSwitch />
        <ThemeToggle />
      </div>
    </header>
  );
};
