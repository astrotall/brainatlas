'use client';

import { useEffect, useId, useState } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { LanguageSwitch } from '@/features/switch-language';
import { ThemeToggle } from '@/features/switch-theme';
import { classNames } from '@/shared/lib';
import { Button, BUTTON_SIZE, BUTTON_VARIANT, Icon, ICON, Logo } from '@/shared/ui';
import { homeHref } from '../config/nav-items';
import type { NavKey } from '../config/nav-items';
import { NavLinks } from './nav-links';

export interface SiteHeaderProps {
  isHome?: boolean;
  activeItem?: NavKey;
}

const ESCAPE_KEY = 'Escape';

export const SiteHeader = ({ isHome = false, activeItem }: SiteHeaderProps): ReactNode => {
  const { t } = useTranslation(['header', 'common']);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuId = useId();

  useEffect(() => {
    if (!isMenuOpen) {
      return undefined;
    }
    const closeOnEscape = (event: KeyboardEvent): void => {
      if (event.key === ESCAPE_KEY) {
        setIsMenuOpen(false);
      }
    };
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [isMenuOpen]);

  const closeMenu = (): void => {
    setIsMenuOpen(false);
  };

  return (
    <header className="relative z-40 border-b border-line bg-page text-ink">
      <div className="flex items-center justify-between gap-4 px-5 py-3 md:px-12">
        <Logo
          href={homeHref(isHome)}
          name={t('common:brand.name')}
          tagline={t('common:brand.tagline')}
          label={t('header:home')}
        />
        <NavLinks
          isHome={isHome}
          activeItem={activeItem}
          className="hidden gap-8 md:flex"
          linkClassName="text-nav"
        />
        <div className="hidden items-center gap-2 md:flex">
          <LanguageSwitch />
          <ThemeToggle />
        </div>
        <Button
          variant={BUTTON_VARIANT.OUTLINE}
          size={BUTTON_SIZE.ICON}
          aria-expanded={isMenuOpen}
          aria-controls={menuId}
          aria-label={isMenuOpen ? t('header:menu.close') : t('header:menu.open')}
          onClick={() => {
            setIsMenuOpen((isOpen) => !isOpen);
          }}
          className="md:hidden"
        >
          <Icon name={isMenuOpen ? ICON.CROSS : ICON.MENU} className="h-5 w-5" />
        </Button>
      </div>
      <div
        id={menuId}
        aria-hidden={!isMenuOpen}
        inert={!isMenuOpen}
        className={classNames(
          'absolute inset-x-0 top-full flex flex-col gap-4 border-b border-line bg-page px-5 pb-5 transition-[opacity,translate,visibility] duration-200 ease-out motion-reduce:transition-none md:hidden',
          isMenuOpen ? 'visible translate-y-0 opacity-100' : 'invisible -translate-y-2 opacity-0',
        )}
      >
        <NavLinks
          isHome={isHome}
          activeItem={activeItem}
          className="flex flex-col"
          linkClassName="border-b border-line text-lead"
          onNavigate={closeMenu}
        />
        <div className="flex items-center gap-2">
          <LanguageSwitch />
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
};
