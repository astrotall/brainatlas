import { render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { describe, expect, it } from 'vitest';
import { PUBLIC_FILE, ROUTE, SECTION_ID, toPublicPath, toSectionAnchor } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { SiteFooter } from './site-footer';

const renderFooter = (isHome: boolean): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <SiteFooter isHome={isHome} />
    </I18nextProvider>,
  );
};

describe('SiteFooter', () => {
  it.each([true, false])('always links both licence files (isHome: %s)', (isHome) => {
    renderFooter(isHome);

    [PUBLIC_FILE.FREESURFER_LICENSE, PUBLIC_FILE.ATLAS_DATA_LICENSE].forEach((file) => {
      expect(screen.getByRole('link', { name: file })).toHaveAttribute('href', toPublicPath(file));
    });
  });

  it('sends the home page back to the top and other pages home', () => {
    renderFooter(true);
    expect(screen.getByRole('link', { name: i18n.t('footer:up.home') })).toHaveAttribute(
      'href',
      toSectionAnchor(SECTION_ID.TOP),
    );
  });

  it('links inner pages back to the home page', () => {
    renderFooter(false);
    expect(screen.getByRole('link', { name: i18n.t('footer:up.page') })).toHaveAttribute(
      'href',
      ROUTE.ROOT,
    );
  });
});
