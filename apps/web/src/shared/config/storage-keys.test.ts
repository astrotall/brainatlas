import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { PUBLIC_DIRECTORY, PUBLIC_FILE } from './public-files';
import type { PublicFile } from './public-files';
import { STORAGE_KEY } from './storage-keys';
import type { StorageKey } from './storage-keys';

const KEY_READERS: ReadonlyArray<readonly [StorageKey, PublicFile]> = [
  [STORAGE_KEY.LANGUAGE, PUBLIC_FILE.ATLAS],
  [STORAGE_KEY.THEME, PUBLIC_FILE.THEME_INIT],
];

describe('localStorage keys shared with public files', () => {
  it.each(KEY_READERS)('keeps %s as a plain string literal in %s', async (key, file) => {
    const page = await readFile(join(process.cwd(), PUBLIC_DIRECTORY, file), 'utf8');

    expect(page).toContain(`'${key}'`);
  });
});
