import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';
import { PUBLIC_DIRECTORY, PUBLIC_FILE } from './public-files';

const EMBED_CLASS = 'atlas-embed';

let atlas = '';

const EMBED_STYLES_LENGTH = 2000;

const embedRules = (): string[] => {
  const start = atlas.indexOf(`html.${EMBED_CLASS}`);
  return atlas
    .slice(start, start + EMBED_STYLES_LENGTH)
    .split('}')
    .filter((rule) => rule.includes(`html.${EMBED_CLASS}`));
};

const ruleFor = (selector: string, declaration: string): boolean =>
  embedRules().some((rule) => {
    const [selectors = '', body = ''] = rule.split('{');
    return (
      selectors
        .split(',')
        .map((part) => part.trim())
        .includes(`html.${EMBED_CLASS} ${selector}`.trim()) && body.includes(declaration)
    );
  });

beforeAll(async () => {
  atlas = await readFile(join(process.cwd(), PUBLIC_DIRECTORY, PUBLIC_FILE.ATLAS), 'utf8');
});

describe('atlas embed mode', () => {
  it('turns embed mode on from the query before any style applies', () => {
    expect(atlas).toContain(`classList.add('${EMBED_CLASS}')`);
  });

  it.each(['', 'body'])(
    'leaves no backdrop behind the model on "html.atlas-embed %s"',
    (selector) => {
      expect(ruleFor(selector, 'background:transparent!important')).toBe(true);
    },
  );

  it('hides the full-screen loading screen, which paints the dark stage colour', () => {
    expect(atlas).toContain('id="loader"');
    expect(ruleFor('#loader', 'display:none!important')).toBe(true);
  });

  it('draws the embedded atlas at most 30 times a second and the full atlas at full rate', () => {
    expect(atlas).toContain('const EMBED_FRAME_MS = 1000 / 30 - 1;');
    expect(atlas).toContain('if (embedMode && ts - lastDraw < EMBED_FRAME_MS) return;');
  });

  it('lets the page scroll over the embedded atlas', () => {
    expect(ruleFor('#stage canvas', 'touch-action:pan-y')).toBe(true);
    expect(atlas).toContain(
      'if (embedMode) return;            // на главной колесо листает страницу',
    );
  });
});
