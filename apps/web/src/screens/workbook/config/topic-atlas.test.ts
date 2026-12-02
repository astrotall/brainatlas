import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { PUBLIC_DIRECTORY, PUBLIC_FILE } from '@/shared/config';
import { TOPIC_ATLAS_MODE } from './topic-atlas';

const atlas = readFileSync(join(process.cwd(), PUBLIC_DIRECTORY, PUBLIC_FILE.ATLAS), 'utf8');

describe('TOPIC_ATLAS_MODE', () => {
  it.each(Object.values(TOPIC_ATLAS_MODE))('names %s, a view the atlas knows', (mode) => {
    const id = mode.split(':').at(-1) ?? mode;

    expect(atlas).toMatch(new RegExp(`id: '${id}'|id === '${id}'`, 'u'));
  });
});
