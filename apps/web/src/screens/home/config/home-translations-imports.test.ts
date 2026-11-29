import { readdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

const UI_DIRECTORY = join(process.cwd(), 'src', 'screens', 'home', 'ui');
const USES_HOME = "useTranslation('home')";
const REGISTERS_HOME = "import '../config/home-translations';";

const componentsUsingHome = async (): Promise<string[]> => {
  const files = (await readdir(UI_DIRECTORY)).filter(
    (file) => file.endsWith('.tsx') && !file.includes('.test.') && !file.includes('.stories.'),
  );
  const sources = await Promise.all(
    files.map(async (file) => [file, await readFile(join(UI_DIRECTORY, file), 'utf8')] as const),
  );
  return sources.filter(([, source]) => source.includes(USES_HOME)).map(([file]) => file);
};

describe('home translations', () => {
  it('are registered by every client component that reads them', async () => {
    const files = await componentsUsingHome();

    expect(files.length).toBeGreaterThan(0);
    for (const file of files) {
      const source = await readFile(join(UI_DIRECTORY, file), 'utf8');
      expect(source, file).toContain(REGISTERS_HOME);
    }
  });
});
