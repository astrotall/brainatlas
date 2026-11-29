import { render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { describe, expect, it } from 'vitest';
import { i18n } from '@/shared/i18n';
import { LibrarySection } from './library-section';

describe('LibrarySection', () => {
  it('never shows a translation key where a link has no description', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <LibrarySection />
      </I18nextProvider>,
    );

    expect(screen.queryByText(/^library\.links\./u)).toBeNull();
    expect(screen.getAllByRole('link').length).toBeGreaterThan(0);
  });
});
