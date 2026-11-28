import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';
import { PUBLIC_DIRECTORY, PUBLIC_FILE } from './public-files';
import { STORAGE_KEY } from './storage-keys';
import { DARK_THEME_CLASS, THEME } from './theme';

interface FakeStorage {
  getItem: (key: string) => string | null;
}

let script = '';

const runWith = (window: object): Set<string> => {
  const classes = new Set<string>();
  const document = { documentElement: { classList: { add: (name: string) => classes.add(name) } } };
  const run = new Function('window', 'document', script);
  run(window, document);
  return classes;
};

const runScript = (storage: FakeStorage): Set<string> => runWith({ localStorage: storage });

const storageWith = (value: string | null): FakeStorage => ({
  getItem: (key) => (key === STORAGE_KEY.THEME ? value : null),
});

beforeAll(async () => {
  script = await readFile(join(process.cwd(), PUBLIC_DIRECTORY, PUBLIC_FILE.THEME_INIT), 'utf8');
});

describe('theme-init.js', () => {
  it('uses the same storage key, value and class as the app', () => {
    expect(script).toContain(`'${STORAGE_KEY.THEME}'`);
    expect(script).toContain(`'${THEME.DARK}'`);
    expect(script).toContain(`'${DARK_THEME_CLASS}'`);
  });

  it('applies the dark class before paint when the stored theme is dark', () => {
    expect(runScript(storageWith(THEME.DARK))).toEqual(new Set([DARK_THEME_CLASS]));
  });

  it.each([THEME.LIGHT, null, '', 'DARK', ' dark', '{"state":{"theme":"dark"}}'])(
    'stays light for the stored value %j',
    (value) => {
      expect(runScript(storageWith(value)).size).toBe(0);
    },
  );

  it('stays light without throwing when storage is unavailable', () => {
    const blocked: FakeStorage = {
      getItem: () => {
        throw new Error('SecurityError');
      },
    };

    expect(runScript(blocked).size).toBe(0);
  });

  it('stays light without throwing when even reading window.localStorage is blocked', () => {
    const blockedWindow = {
      get localStorage(): FakeStorage {
        throw new Error('SecurityError');
      },
    };

    expect(runWith(blockedWindow).size).toBe(0);
  });
});
