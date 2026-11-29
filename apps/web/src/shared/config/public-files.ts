export const PUBLIC_DIRECTORY = 'public';

export const PUBLIC_FILE = {
  ATLAS: 'mozg-3d-atlas-2.html',
  ATLAS_PREVIEW: 'atlas-preview.jpg',
  FREESURFER_LICENSE: 'LICENSE-freesurfer.txt',
  ATLAS_DATA_LICENSE: 'LICENSE-atlas-data.txt',
  THEME_INIT: 'theme-init.js',
} as const;

export type PublicFile = (typeof PUBLIC_FILE)[keyof typeof PUBLIC_FILE];

export const PUBLIC_FILES: readonly PublicFile[] = Object.values(PUBLIC_FILE);

export const ATLAS_SHA256 = '884dbfba91d30cd7f2f7e7441be464ff7a808e545f6010aa97ffd9e27ab45522';

export const toPublicPath = (file: PublicFile): string => `/${file}`;
