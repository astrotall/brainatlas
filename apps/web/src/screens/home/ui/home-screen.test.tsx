import { render } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { describe, expect, it } from 'vitest';
import { SECTION_ID } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { HomeScreen } from './home-screen';

describe('HomeScreen', () => {
  it.each(Object.values(SECTION_ID))('renders the #%s section the header links to', (id) => {
    const { container } = render(
      <I18nextProvider i18n={i18n}>
        <HomeScreen />
      </I18nextProvider>,
    );

    expect(container.querySelector(`#${id}`)).not.toBeNull();
  });
});
