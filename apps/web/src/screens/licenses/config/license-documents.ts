import { PUBLIC_FILE, ROUTE } from '@/shared/config';
import type { PublicFile } from '@/shared/config';

export const LICENSE_DOCUMENT = {
  FREESURFER: 'freesurfer',
  ATLAS_DATA: 'atlasData',
} as const;

export type LicenseDocumentId = (typeof LICENSE_DOCUMENT)[keyof typeof LICENSE_DOCUMENT];

export interface LicenseDocumentSource {
  id: LicenseDocumentId;
  file: PublicFile;
  route: string;
}

export const LICENSE_DOCUMENTS: readonly LicenseDocumentSource[] = [
  {
    id: LICENSE_DOCUMENT.FREESURFER,
    file: PUBLIC_FILE.FREESURFER_LICENSE,
    route: ROUTE.LICENSE_FREESURFER,
  },
  {
    id: LICENSE_DOCUMENT.ATLAS_DATA,
    file: PUBLIC_FILE.ATLAS_DATA_LICENSE,
    route: ROUTE.LICENSE_ATLAS_DATA,
  },
];

export const licenseDocument = (id: LicenseDocumentId): LicenseDocumentSource => {
  const document = LICENSE_DOCUMENTS.find((candidate) => candidate.id === id);
  if (document === undefined) {
    throw new RangeError(id);
  }
  return document;
};
