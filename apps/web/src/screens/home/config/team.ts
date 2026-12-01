import { BRAND_COLOR, PUBLIC_FILE } from '@/shared/config';
import type { BrandColor, PublicFile } from '@/shared/config';

export const TEAM_MEMBER = {
  ILYA_KUDRYASHOV: 'ilyaKudryashov',
  ALEXANDER_ZHAMKOCHYAN: 'alexanderZhamkochyan',
  MARGARITA_FEDINA: 'margaritaFedina',
} as const;

export type TeamMemberId = (typeof TEAM_MEMBER)[keyof typeof TEAM_MEMBER];

export const TEAM_CONTACT = {
  EMAIL: 'email',
  INSTAGRAM: 'instagram',
} as const;

export type TeamContactKind = (typeof TEAM_CONTACT)[keyof typeof TEAM_CONTACT];

export interface TeamContact {
  kind: TeamContactKind;
  href: string;
  handle: string;
}

export interface TeamMember {
  id: TeamMemberId;
  color: BrandColor;
  avatar: PublicFile;
  contacts: readonly TeamContact[];
}

const email = (address: string): TeamContact => ({
  kind: TEAM_CONTACT.EMAIL,
  href: `mailto:${address}`,
  handle: address,
});

export const TEAM: readonly TeamMember[] = [
  {
    id: TEAM_MEMBER.ILYA_KUDRYASHOV,
    color: BRAND_COLOR.RED,
    avatar: PUBLIC_FILE.TEAM_AVATAR_SUNGLASSES,
    contacts: [email('ilyakudrcorp@gmail.com')],
  },
  {
    id: TEAM_MEMBER.ALEXANDER_ZHAMKOCHYAN,
    color: BRAND_COLOR.AMBER,
    avatar: PUBLIC_FILE.TEAM_AVATAR_DISGUISE,
    contacts: [
      email('alexzham13@gmail.com'),
      {
        kind: TEAM_CONTACT.INSTAGRAM,
        href: 'https://www.instagram.com/alexzham13/',
        handle: '@alexzham13',
      },
    ],
  },
  {
    id: TEAM_MEMBER.MARGARITA_FEDINA,
    color: BRAND_COLOR.GREEN,
    avatar: PUBLIC_FILE.TEAM_AVATAR_GRIN,
    contacts: [email('mafedina17@gmail.com')],
  },
];
