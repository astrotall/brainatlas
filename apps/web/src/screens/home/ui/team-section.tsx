'use client';

import '../config/home-translations';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SECTION_ID, toPublicPath } from '@/shared/config';
import { Section, SectionHeading } from '@/shared/ui';
import { TEAM, TEAM_CONTACT } from '../config/team';
import type { TeamContact } from '../config/team';
import { TeamAvatar } from './team-avatar';
import { TeamMemberCard } from './team-member-card';
import type { TeamMemberLink } from './team-member-card';

export const TeamSection = (): ReactNode => {
  const { t } = useTranslation('home');

  const toLink = (contact: TeamContact): TeamMemberLink => ({
    href: contact.href,
    label:
      contact.kind === TEAM_CONTACT.EMAIL
        ? contact.handle
        : `${t(`team.${contact.kind}`)} ${contact.handle}`,
    isExternal: contact.kind !== TEAM_CONTACT.EMAIL,
  });

  return (
    <Section id={SECTION_ID.TEAM}>
      <SectionHeading title={t('team.title')} intro={t('team.intro')} />
      <ul className="m-0 grid list-none grid-cols-1 gap-x-6 gap-y-9 p-0 sm:grid-cols-2 md:grid-cols-3">
        {TEAM.map((member) => (
          <li key={member.id}>
            <TeamMemberCard
              name={t(`team.members.${member.id}`)}
              role={t('team.role')}
              color={member.color}
              avatar={<TeamAvatar src={toPublicPath(member.avatar)} />}
              links={member.contacts.map(toLink)}
            />
          </li>
        ))}
      </ul>
    </Section>
  );
};
