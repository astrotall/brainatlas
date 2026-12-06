import { act, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, describe, expect, it } from 'vitest';
import { DEFAULT_LOCALE, SECTION_ID, toSectionAnchor } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { HEADER_FLOAT_OFFSET_PX, NAV_KEY } from '../config/nav-items';
import { SiteHeader } from './site-header';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'header');

const renderHeader = (): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <SiteHeader isHome activeItem={NAV_KEY.LIBRARY} />
    </I18nextProvider>,
  );
};

const menuButton = (): HTMLElement =>
  screen.getByRole('button', { name: new RegExp(`${t('menu.open')}|${t('menu.close')}`, 'u') });

const menuPanel = (): HTMLElement => {
  const menu = document.getElementById(menuButton().getAttribute('aria-controls') ?? '');
  if (menu === null) {
    throw new Error('menu is not rendered');
  }
  return menu;
};

const expectClosed = (menu: HTMLElement): void => {
  expect(menu).toHaveAttribute('aria-hidden', 'true');
  expect(menu).toHaveAttribute('inert');
  expect(menuButton()).toHaveAttribute('aria-expanded', 'false');
};

const openMenu = async (): Promise<HTMLElement> => {
  await userEvent.click(menuButton());
  return menuPanel();
};

describe('SiteHeader menu', () => {
  it('keeps the phone menu closed until the button is pressed', () => {
    renderHeader();

    expectClosed(menuPanel());
    expect(menuButton()).toHaveAccessibleName(t('menu.open'));
    expect(screen.getAllByRole('navigation')).toHaveLength(1);
  });

  it('opens with every section, the active one marked, and the switches', async () => {
    renderHeader();
    const menu = await openMenu();

    expect(menuButton()).toHaveAttribute('aria-expanded', 'true');
    expect(menu).toHaveAttribute('aria-hidden', 'false');
    expect(menu).not.toHaveAttribute('inert');
    expect(screen.getAllByRole('navigation')).toHaveLength(2);
    expect(menuButton()).toHaveAccessibleName(t('menu.close'));
    const links = within(menu).getAllByRole('link');
    expect(links.map((link) => link.textContent)).toEqual(
      Object.values(NAV_KEY).map((key) => t(`nav.${key}`)),
    );
    expect(within(menu).getByRole('link', { name: t('nav.library') })).toHaveAttribute(
      'aria-current',
      'page',
    );
    expect(
      within(menu).getByRole('group', { name: i18n.t('common:language.label') }),
    ).toBeVisible();
    expect(
      within(menu).getByRole('button', { name: i18n.t('common:theme.toDark') }),
    ).toBeInTheDocument();
  });

  it('closes when a section is chosen, so the anchor is not covered', async () => {
    renderHeader();
    const menu = await openMenu();
    const reviews = within(menu).getByRole('link', { name: t('nav.reviews') });

    expect(reviews).toHaveAttribute('href', toSectionAnchor(SECTION_ID.REVIEWS));
    await userEvent.click(reviews);
    expectClosed(menu);
  });

  it('closes on Escape and on a second press of the button', async () => {
    renderHeader();
    const menu = await openMenu();

    await userEvent.keyboard('{Escape}');
    expectClosed(menu);

    await openMenu();
    await userEvent.click(menuButton());
    expectClosed(menu);
  });
});

const scrollPageTo = (y: number): void => {
  act(() => {
    Object.defineProperty(window, 'scrollY', { value: y, configurable: true });
    fireEvent.scroll(window);
  });
};

const desktopNav = (): HTMLElement => {
  const [nav] = screen.getAllByRole('navigation');
  if (nav === undefined) {
    throw new Error('header navigation is not rendered');
  }
  return nav;
};

describe('SiteHeader while scrolling', () => {
  afterEach(() => {
    scrollPageTo(0);
  });

  it('keeps the sections and the menu button in the header at the top of the page', () => {
    renderHeader();
    scrollPageTo(HEADER_FLOAT_OFFSET_PX);

    expect(desktopNav()).not.toHaveClass('fixed');
    expect(menuButton().parentElement).not.toHaveClass('fixed');
  });

  it('pins the sections and the menu button once the header has scrolled away', () => {
    renderHeader();
    scrollPageTo(HEADER_FLOAT_OFFSET_PX + 1);

    expect(desktopNav()).toHaveClass('fixed');
    expect(within(desktopNav()).getAllByRole('link')).toHaveLength(Object.values(NAV_KEY).length);
    expect(menuButton().parentElement).toHaveClass('fixed');
  });

  it('opens the menu under the pinned button and unpins it back at the top', async () => {
    renderHeader();
    scrollPageTo(HEADER_FLOAT_OFFSET_PX + 1);
    const menu = await openMenu();

    expect(menu).toHaveClass('fixed');
    scrollPageTo(0);
    expect(menu).not.toHaveClass('fixed');
    expect(desktopNav()).not.toHaveClass('fixed');
  });
});

describe('SiteHeader floating sections', () => {
  const scrollPageTo = (y: number): void => {
    act(() => {
      Object.defineProperty(window, 'scrollY', { value: y, configurable: true });
      fireEvent.scroll(window);
    });
  };

  const sections = (): HTMLElement => {
    const [desktop] = screen.getAllByRole('navigation', { name: t('nav.label') });
    if (desktop === undefined) {
      throw new Error('no sections');
    }
    return desktop;
  };

  afterEach(() => {
    scrollPageTo(0);
  });

  it('tucks away while the page scrolls down and comes back on the way up', () => {
    renderHeader();

    scrollPageTo(HEADER_FLOAT_OFFSET_PX + 400);
    expect(sections()).toHaveClass('opacity-0');

    scrollPageTo(HEADER_FLOAT_OFFSET_PX + 200);
    expect(sections()).not.toHaveClass('opacity-0');
    expect(sections()).toHaveClass('fixed');
  });

  it('stays in place at the top of the page whatever the direction', () => {
    renderHeader();

    scrollPageTo(HEADER_FLOAT_OFFSET_PX - 10);

    expect(sections()).not.toHaveClass('opacity-0');
    expect(sections()).not.toHaveClass('fixed');
  });
});
