import { render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { describe, expect, it } from 'vitest';
import { DEFAULT_LOCALE, ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { LICENSE_DOCUMENT, licenseDocument } from '../config/license-documents';
import { LicenseDocumentContent } from './license-document-content';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'licenses');

describe('LicenseDocumentContent', () => {
  it('shows the full text as headings and paragraphs and leads back to all licences', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <LicenseDocumentContent
          document={licenseDocument(LICENSE_DOCUMENT.FREESURFER)}
          blocks={[
            { kind: 'heading', text: 'PART C. MISCELLANEOUS' },
            { kind: 'paragraph', text: 'FreeSurfer Software License Agreement' },
          ]}
        />
      </I18nextProvider>,
    );

    expect(screen.getByRole('heading', { name: 'PART C. MISCELLANEOUS' })).toBeInTheDocument();
    expect(screen.getByText('FreeSurfer Software License Agreement').tagName).toBe('P');
    expect(document.querySelector('pre')).toBeNull();
    expect(screen.getByRole('link', { name: t('back') })).toHaveAttribute('href', ROUTE.LICENSES);
    expect(document.title).toBe(t('documents.freesurfer.meta.title'));
  });

  it('maps each document to its own page', () => {
    expect(licenseDocument(LICENSE_DOCUMENT.FREESURFER).route).toBe(ROUTE.LICENSE_FREESURFER);
    expect(licenseDocument(LICENSE_DOCUMENT.ATLAS_DATA).route).toBe(ROUTE.LICENSE_ATLAS_DATA);
  });
});
