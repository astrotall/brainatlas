export const LICENSE_BLOCK = {
  HEADING: 'heading',
  PARAGRAPH: 'paragraph',
} as const;

export type LicenseBlockKind = (typeof LICENSE_BLOCK)[keyof typeof LICENSE_BLOCK];

export interface LicenseBlock {
  kind: LicenseBlockKind;
  text: string;
}

const UNDERLINE = /^[=-]{3,}$/u;
const PART_HEADING = /^PART [A-Z]\b/u;
const SHOUTED_HEADING_MAX = 80;
const LOWERCASE = /\p{Ll}/u;
const LETTER = /\p{L}/u;

const join = (lines: readonly string[]): string => lines.join(' ').replace(/\s+/gu, ' ').trim();

const isShouted = (line: string): boolean =>
  line.length <= SHOUTED_HEADING_MAX && LETTER.test(line) && !LOWERCASE.test(line);

const chunkToBlocks = (lines: readonly string[]): LicenseBlock[] => {
  const underline = lines.findIndex((line) => UNDERLINE.test(line));
  if (underline > 0) {
    const rest = lines.slice(underline + 1);
    return [
      { kind: LICENSE_BLOCK.HEADING, text: join(lines.slice(0, underline)) },
      ...(rest.length === 0 ? [] : [{ kind: LICENSE_BLOCK.PARAGRAPH, text: join(rest) }]),
    ];
  }
  const [first = ''] = lines;
  const isHeading = PART_HEADING.test(first) || (lines.length === 1 && isShouted(first));
  return [{ kind: isHeading ? LICENSE_BLOCK.HEADING : LICENSE_BLOCK.PARAGRAPH, text: join(lines) }];
};

export const parseLicenseText = (text: string): LicenseBlock[] =>
  text
    .replace(/\r\n?/gu, '\n')
    .split(/\n\s*\n/u)
    .map((chunk) =>
      chunk
        .split('\n')
        .map((line) => line.trim())
        .filter((line) => line !== ''),
    )
    .filter((lines) => lines.length > 0)
    .flatMap(chunkToBlocks);
