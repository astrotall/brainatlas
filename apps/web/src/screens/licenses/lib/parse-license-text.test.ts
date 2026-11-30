import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { PUBLIC_DIRECTORY, PUBLIC_FILE } from '@/shared/config';
import { LICENSE_BLOCK, parseLicenseText } from './parse-license-text';

const heading = (text: string): object => ({ kind: LICENSE_BLOCK.HEADING, text });
const paragraph = (text: string): object => ({ kind: LICENSE_BLOCK.PARAGRAPH, text });

const words = (text: string): string =>
  text
    .replace(/[=-]{3,}/gu, ' ')
    .replace(/\s+/gu, ' ')
    .trim();

describe('parseLicenseText', () => {
  it('turns hard-wrapped lines into one paragraph', () => {
    expect(parseLicenseText('(a) you accept and adhere to all\nof the terms;\n\n(b) next')).toEqual(
      [paragraph('(a) you accept and adhere to all of the terms;'), paragraph('(b) next')],
    );
  });

  it('reads an underlined line as a heading and keeps the text under it', () => {
    expect(
      parseLicenseText(
        '2. MNI152 template\n   -----------\n   Copyright (C) 1993\n   McGill University.',
      ),
    ).toEqual([heading('2. MNI152 template'), paragraph('Copyright (C) 1993 McGill University.')]);
  });

  it('reads a PART line and a shouted line as headings', () => {
    expect(
      parseLicenseText(
        'PART B. DOWNLOADING AGREEMENT\n("Software License").\n\nPART C. MISCELLANEOUS\n\nDISCLAIMER',
      ),
    ).toEqual([
      heading('PART B. DOWNLOADING AGREEMENT ("Software License").'),
      heading('PART C. MISCELLANEOUS'),
      heading('DISCLAIMER'),
    ]);
  });

  it('handles Windows line endings and blank lines made of spaces', () => {
    expect(parseLicenseText('one\r\ntwo\r\n   \r\nthree')).toEqual([
      paragraph('one two'),
      paragraph('three'),
    ]);
  });

  it.each([PUBLIC_FILE.FREESURFER_LICENSE, PUBLIC_FILE.ATLAS_DATA_LICENSE])(
    'keeps every word of %s, so the page shows the licence verbatim',
    async (file) => {
      const text = await readFile(join(process.cwd(), PUBLIC_DIRECTORY, file), 'utf8');
      const blocks = parseLicenseText(text);

      expect(blocks.length).toBeGreaterThan(5);
      expect(words(blocks.map((block) => block.text).join(' '))).toBe(words(text));
    },
  );
});
