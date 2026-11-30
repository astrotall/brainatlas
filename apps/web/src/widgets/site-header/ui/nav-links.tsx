import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { useLocale } from '@/shared/i18n';
import { classNames } from '@/shared/lib';
import { buildNavItems } from '../config/nav-items';
import type { NavKey } from '../config/nav-items';

export interface NavLinksProps {
  isHome: boolean;
  activeItem: NavKey | undefined;
  className: string;
  linkClassName: string;
  onNavigate?: () => void;
}

export const NavLinks = ({
  isHome,
  activeItem,
  className,
  linkClassName,
  onNavigate,
}: NavLinksProps): ReactNode => {
  const { t } = useTranslation('header');
  const locale = useLocale();

  return (
    <nav aria-label={t('nav.label')} className={className}>
      {buildNavItems(isHome, locale).map((item) => {
        const isActive = item.key === activeItem;
        return (
          <a
            key={item.key}
            href={item.href}
            aria-current={isActive ? 'page' : undefined}
            onClick={onNavigate}
            className={classNames(
              'flex min-h-11 items-center font-semibold whitespace-nowrap hover:text-ink',
              linkClassName,
              isActive ? 'text-ink' : 'text-muted',
            )}
          >
            {t(`nav.${item.key}`)}
          </a>
        );
      })}
    </nav>
  );
};
