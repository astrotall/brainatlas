export const PUBLIC_DIRECTORY = 'public';

export const PUBLIC_FILE = {
  ATLAS: 'mozg-3d-atlas-2.html',
  ATLAS_PREVIEW: 'atlas-preview.jpg',
  FREESURFER_LICENSE: 'LICENSE-freesurfer.txt',
  ATLAS_DATA_LICENSE: 'LICENSE-atlas-data.txt',
  THEME_INIT: 'theme-init.js',
  LOCALE_INIT: 'locale-init.js',
  TEAM_AVATAR_DISGUISE: 'team-avatar-disguise.json',
  TEAM_AVATAR_GRIN: 'team-avatar-grin.json',
  TEAM_AVATAR_SUNGLASSES: 'team-avatar-sunglasses.json',
} as const;

export const ATLAS_PREVIEW_SIZE = { width: 880, height: 632 } as const;

export type PublicFile = (typeof PUBLIC_FILE)[keyof typeof PUBLIC_FILE];

export const PUBLIC_FILES: readonly PublicFile[] = Object.values(PUBLIC_FILE);

export const ATLAS_SHA256 = '968705b9b75982b66fd13d3e4b5a77f27a7209a3ca1e3a47529fd00acba1e269';

export const toPublicPath = (file: PublicFile): string => `/${file}`;
