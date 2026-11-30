import type { Metadata } from 'next';
import { DEFAULT_LOCALE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { pageMetadata } from '@/shared/lib';
import { LICENSE_DOCUMENT, licenseDocument } from './license-documents';
import type { LicenseDocumentId } from './license-documents';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'licenses');

const documentMetadata = (id: LicenseDocumentId): Metadata =>
  pageMetadata({
    title: t(`documents.${id}.meta.title`),
    description: t(`documents.${id}.meta.description`),
    path: licenseDocument(id).route,
  });

export const freesurferLicenseMetadata = documentMetadata(LICENSE_DOCUMENT.FREESURFER);

export const atlasDataLicenseMetadata = documentMetadata(LICENSE_DOCUMENT.ATLAS_DATA);
