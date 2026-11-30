import { render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { describe, expect, it } from 'vitest';
import { countSources, LIBRARY_GROUPS } from '@/entities/library';
import { DEFAULT_LOCALE, ROUTE, SECTION_ID } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { LibrarySection } from './library-section';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'library');

const renderSection = (): HTMLElement => {
  const { container } = render(
    <I18nextProvider i18n={i18n}>
      <LibrarySection />
    </I18nextProvider>,
  );
  return container;
};

const allSourcesLink = (): Promise<HTMLElement> =>
  screen.findByRole('link', { name: t('section.all') });

describe('LibrarySection', () => {
  it('keeps the #resources anchor in place before the body loads', () => {
    const container = renderSection();

    expect(container.querySelector(`#${SECTION_ID.RESOURCES}`)).not.toBeNull();
  });

  it('loads three picks per group, not the whole list, and links to the full library', async () => {
    renderSection();

    expect(await allSourcesLink()).toHaveAttribute('href', ROUTE.LIBRARY);
    LIBRARY_GROUPS.forEach((group) => {
      const heading = screen.getByRole('heading', { name: t(`groups.${group.id}.title`) });
      expect(heading.closest('section')?.querySelector('ul')?.children).toHaveLength(3);
    });
    expect(screen.getAllByRole('listitem').length).toBeLessThan(countSources(LIBRARY_GROUPS));
  });

  it('never shows a raw translation key or a bare video id', async () => {
    const container = renderSection();
    await allSourcesLink();

    expect(container.textContent).not.toMatch(/(sources|kinds|groups|section)\.[a-z]/u);
    expect(container.textContent).not.toMatch(/YouTube · [\w-]{11}/u);
  });
});
