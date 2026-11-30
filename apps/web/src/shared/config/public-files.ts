export const PUBLIC_DIRECTORY = 'public';

export const PUBLIC_FILE = {
  ATLAS: 'mozg-3d-atlas-2.html',
  ATLAS_PREVIEW: 'atlas-preview.jpg',
  FREESURFER_LICENSE: 'LICENSE-freesurfer.txt',
  ATLAS_DATA_LICENSE: 'LICENSE-atlas-data.txt',
  THEME_INIT: 'theme-init.js',
} as const;

export const ATLAS_PREVIEW_SIZE = { width: 880, height: 632 } as const;

export type PublicFile = (typeof PUBLIC_FILE)[keyof typeof PUBLIC_FILE];

export const PUBLIC_FILES: readonly PublicFile[] = Object.values(PUBLIC_FILE);

export const ATLAS_SHA256 = '32213fb780bd37ae96e04ad66c8d7f28a290f3190ee73af91eda12a0971b99cc';

export const toPublicPath = (file: PublicFile): string => `/${file}`;
