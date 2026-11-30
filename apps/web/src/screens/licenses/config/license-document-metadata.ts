import type { Metadata } from 'next';
import type { Locale } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { byLocale, pageMetadata } from '@/shared/lib';
import { LICENSE_DOCUMENT, licenseDocument } from './license-documents';
import type { LicenseDocumentId } from './license-documents';

const documentMetadata = (id: LicenseDocumentId): Readonly<Record<Locale, Metadata>> =>
  byLocale((locale) => {
    const t = i18n.getFixedT(locale, 'licenses');
    return pageMetadata({
      title: t(`documents.${id}.meta.title`),
      description: t(`documents.${id}.meta.description`),
      path: licenseDocument(id).route,
      locale,
    });
  });

export const freesurferLicenseMetadata = documentMetadata(LICENSE_DOCUMENT.FREESURFER);

export const atlasDataLicenseMetadata = documentMetadata(LICENSE_DOCUMENT.ATLAS_DATA);
