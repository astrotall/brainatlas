import type { ReactNode } from 'react';
import { LanguageSwitch } from '@/features/switch-language';
import { ThemeToggle } from '@/features/switch-theme';
import { classNames } from '@/shared/lib';
import type { NavKey } from '../config/nav-items';
import { NavLinks } from './nav-links';

export interface MobileMenuProps {
  id: string;
  isOpen: boolean;
  isFloating: boolean;
  isHome: boolean;
  activeItem: NavKey | undefined;
  onNavigate: () => void;
}

export const MobileMenu = ({
  id,
  isOpen,
  isFloating,
  isHome,
  activeItem,
  onNavigate,
}: MobileMenuProps): ReactNode => (
  <div
    id={id}
    aria-hidden={!isOpen}
    inert={!isOpen}
    className={classNames(
      'flex flex-col gap-4 border-line bg-page px-5 pb-5 transition-[opacity,translate,visibility] duration-200 ease-out motion-reduce:transition-none lg:hidden',
      isFloating
        ? 'fixed inset-x-3 top-17 rounded-panel border pt-1 shadow-lg'
        : 'absolute inset-x-0 top-full border-b',
      isOpen ? 'visible translate-y-0 opacity-100' : 'invisible -translate-y-2 opacity-0',
    )}
  >
    <NavLinks
      isHome={isHome}
      activeItem={activeItem}
      className="flex flex-col"
      linkClassName="border-b border-line text-lead"
      onNavigate={onNavigate}
    />
    <div className="flex items-center gap-2">
      <LanguageSwitch />
      <ThemeToggle />
    </div>
  </div>
);
