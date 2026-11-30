import { render, screen, within } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { describe, expect, it } from 'vitest';
import { DEFAULT_LOCALE, SECTION_ID } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { TEAM } from '../config/team';
import { TeamSection } from './team-section';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'home');

const renderSection = (): HTMLElement =>
  render(
    <I18nextProvider i18n={i18n}>
      <TeamSection />
    </I18nextProvider>,
  ).container;

describe('TeamSection', () => {
  it('lists every creator with the creator role under the #team anchor', () => {
    const container = renderSection();

    expect(container.querySelector(`#${SECTION_ID.TEAM}`)).not.toBeNull();
    TEAM.forEach((member) => {
      expect(screen.getByText(t(`team.members.${member.id}`))).toBeInTheDocument();
    });
    expect(screen.getAllByText(t('team.role'))).toHaveLength(TEAM.length);
  });

  it('links each e-mail with mailto and Instagram in a new tab', () => {
    renderSection();

    expect(screen.getByRole('link', { name: 'ilyakudrcorp@gmail.com' })).toHaveAttribute(
      'href',
      'mailto:ilyakudrcorp@gmail.com',
    );
    const instagram = screen.getByRole('link', { name: /@alexzham13/u });
    expect(instagram).toHaveAttribute('href', 'https://www.instagram.com/alexzham13/');
    expect(instagram).toHaveAttribute('target', '_blank');
  });

  it('keeps each person’s links inside their own card', () => {
    renderSection();
    const card = screen.getByText(t('team.members.margaritaFedina')).closest('li');

    expect(within(card ?? document.body).getAllByRole('link')).toHaveLength(1);
  });
});
