'use client';

import { useEffect, useId, useState } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { LanguageSwitch } from '@/features/switch-language';
import { ThemeToggle } from '@/features/switch-theme';
import { useLocale } from '@/shared/i18n';
import { classNames, SCROLL_DIRECTION, useIsScrolledPast, useScrollDirection } from '@/shared/lib';
import { Button, BUTTON_SIZE, BUTTON_VARIANT, Icon, ICON, Logo } from '@/shared/ui';
import { HEADER_FLOAT_OFFSET_PX, homeHref } from '../config/nav-items';
import type { NavKey } from '../config/nav-items';
import { MobileMenu } from './mobile-menu';
import { sectionsClassName } from './sections-class-name';
import { NavLinks } from './nav-links';
import { SkipLink } from './skip-link';

export interface SiteHeaderProps {
  isHome?: boolean;
  activeItem?: NavKey;
}

const ESCAPE_KEY = 'Escape';

export const SiteHeader = ({ isHome = false, activeItem }: SiteHeaderProps): ReactNode => {
  const { t } = useTranslation(['header', 'common']);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuId = useId();
  const locale = useLocale();
  const isFloating = useIsScrolledPast(HEADER_FLOAT_OFFSET_PX);
  const scrollDirection = useScrollDirection();
  const isTucked = isFloating && scrollDirection === SCROLL_DIRECTION.DOWN;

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
      <SkipLink />
      <div className="flex items-center justify-between gap-4 px-5 py-3 md:px-12">
        <Logo
          href={homeHref(isHome, locale)}
          name={t('common:brand.name')}
          tagline={t('common:brand.tagline')}
          label={t('header:home')}
        />
        <NavLinks
          isHome={isHome}
          activeItem={activeItem}
          className={sectionsClassName(isFloating, isTucked)}
          linkClassName="text-nav"
        />
        <div className="hidden items-center gap-2 lg:flex">
          <LanguageSwitch />
          <ThemeToggle />
        </div>
        <div
          className={classNames(
            'lg:hidden',
            isFloating &&
              'fixed top-3 right-5 animate-float-in rounded-full bg-page shadow-lg motion-reduce:animate-none',
          )}
        >
          <Button
            variant={BUTTON_VARIANT.OUTLINE}
            size={BUTTON_SIZE.ICON}
            aria-expanded={isMenuOpen}
            aria-controls={menuId}
            aria-label={isMenuOpen ? t('header:menu.close') : t('header:menu.open')}
            onClick={() => {
              setIsMenuOpen((isOpen) => !isOpen);
            }}
          >
            <Icon name={isMenuOpen ? ICON.CROSS : ICON.MENU} className="h-5 w-5" />
          </Button>
        </div>
      </div>
      <MobileMenu
        id={menuId}
        isOpen={isMenuOpen}
        isFloating={isFloating}
        isHome={isHome}
        activeItem={activeItem}
        onNavigate={closeMenu}
      />
    </header>
  );
};
