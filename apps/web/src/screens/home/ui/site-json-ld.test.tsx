import { render } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { describe, expect, it } from 'vitest';
import { LOCALE, SITE_URL } from '@/shared/config';
import type { Locale } from '@/shared/config';
import { i18nFor } from '@/shared/i18n';
import { SiteJsonLd } from './site-json-ld';

const readJsonLd = (locale: Locale): string => {
  const { container } = render(
    <I18nextProvider i18n={i18nFor(locale)}>
      <SiteJsonLd />
    </I18nextProvider>,
  );
  return container.querySelector('script[type="application/ld+json"]')?.textContent ?? '';
};

describe('SiteJsonLd', () => {
  it('describes the site as schema.org data that cannot close its own script tag', () => {
    const text = readJsonLd(LOCALE.RU);

    expect(text).not.toContain('<');
    expect(JSON.parse(text)).toMatchObject({
      '@type': 'WebSite',
      name: 'Neuroctivity',
      url: `${SITE_URL}/`,
      inLanguage: 'ru',
      availableLanguage: ['ru', 'en'],
      publisher: {
        '@type': 'Organization',
        sameAs: ['https://t.me/weareconnectedd'],
      },
    });
    expect(JSON.parse(text).publisher.founder).toHaveLength(3);
  });

  it('describes the English home page in English at its own address', () => {
    const russian = JSON.parse(readJsonLd(LOCALE.RU));
    const english = JSON.parse(readJsonLd(LOCALE.EN));

    expect(english).toMatchObject({ url: `${SITE_URL}/en`, inLanguage: 'en' });
    expect(english.description).not.toBe(russian.description);
    expect(english.publisher.founder[0].name).not.toBe(russian.publisher.founder[0].name);
  });
});
