export const PUBLIC_DIRECTORY = 'public';

export const PUBLIC_FILE = {
  ATLAS: 'mozg-3d-atlas-2.html',
  ATLAS_PREVIEW: 'atlas-preview.jpg',
  FREESURFER_LICENSE: 'LICENSE-freesurfer.txt',
  ATLAS_DATA_LICENSE: 'LICENSE-atlas-data.txt',
  THEME_INIT: 'theme-init.js',
  LOCALE_INIT: 'locale-init.js',
  TEAM_AVATAR_SMIRK: 'team-avatar-smirk.json',
  TEAM_AVATAR_WINK: 'team-avatar-wink.json',
  TEAM_AVATAR_SUNGLASSES: 'team-avatar-sunglasses.json',
} as const;

export const ATLAS_PREVIEW_SIZE = { width: 880, height: 632 } as const;

export type PublicFile = (typeof PUBLIC_FILE)[keyof typeof PUBLIC_FILE];

export const PUBLIC_FILES: readonly PublicFile[] = Object.values(PUBLIC_FILE);

export const ATLAS_SHA256 = '3e9815d4d2000f3090db70f284c6415b3a76db0b63ed7e38143419b39cfbbeb7';

export const toPublicPath = (file: PublicFile): string => `/${file}`;
