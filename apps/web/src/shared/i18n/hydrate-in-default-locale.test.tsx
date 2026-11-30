import { render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import { renderToString } from 'react-dom/server';
import { useTranslation } from 'react-i18next';
import { afterEach, describe, expect, it } from 'vitest';
import { DEFAULT_LOCALE, LOCALE } from '@/shared/config';
import { HydrateInDefaultLocale } from './hydrate-in-default-locale';
import { i18n } from './i18n';

const ScrollToTopLabel = (): ReactNode => {
  const { t } = useTranslation('common');
  return <span>{t('scrollToTop')}</span>;
};

const label = (locale: string): string => i18n.getFixedT(locale, 'common')('scrollToTop');

describe('HydrateInDefaultLocale', () => {
  afterEach(async () => {
    await i18n.changeLanguage(DEFAULT_LOCALE);
  });

  it('renders the static HTML language first, even after the visitor switched', async () => {
    await i18n.changeLanguage(LOCALE.EN);

    const html = renderToString(
      <HydrateInDefaultLocale>
        <ScrollToTopLabel />
      </HydrateInDefaultLocale>,
    );

    expect(html).toContain(label(DEFAULT_LOCALE));
    expect(html).not.toContain(label(LOCALE.EN));
  });

  it('switches to the visitor language once mounted and follows later switches', async () => {
    await i18n.changeLanguage(LOCALE.EN);
    render(
      <HydrateInDefaultLocale>
        <ScrollToTopLabel />
      </HydrateInDefaultLocale>,
    );

    expect(await screen.findByText(label(LOCALE.EN))).toBeInTheDocument();
    await i18n.changeLanguage(LOCALE.RU);
    expect(await screen.findByText(label(LOCALE.RU))).toBeInTheDocument();
  });
});
