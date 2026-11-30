import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { SITE_URL } from '@/shared/config';
import { SiteJsonLd } from './site-json-ld';

describe('SiteJsonLd', () => {
  it('describes the site as schema.org data that cannot close its own script tag', () => {
    const { container } = render(<SiteJsonLd />);
    const script = container.querySelector('script[type="application/ld+json"]');
    const text = script?.textContent ?? '';

    expect(text).not.toContain('<');
    expect(JSON.parse(text)).toMatchObject({
      '@type': 'WebSite',
      name: 'Neuroctivity',
      url: `${SITE_URL}/`,
      inLanguage: ['ru', 'en'],
      publisher: {
        '@type': 'Organization',
        sameAs: ['https://t.me/weareconnectedd'],
      },
    });
    expect(JSON.parse(text).publisher.founder).toHaveLength(3);
  });
});
