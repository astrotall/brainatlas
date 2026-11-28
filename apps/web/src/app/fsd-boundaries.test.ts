import { join } from 'node:path';
import { ESLint } from 'eslint';
import { describe, expect, it } from 'vitest';

const BOUNDARIES_RULE = 'boundaries/dependencies';

const PROBE_FILE = {
  SHARED_API: join('src', 'shared', 'api', 'boundaries-probe.ts'),
  SHARED_CONFIG: join('src', 'shared', 'config', 'boundaries-probe.ts'),
} as const;

interface ImportCase {
  name: string;
  file: string;
  source: string;
  symbol: string;
}

const eslint = new ESLint({
  cwd: process.cwd(),
  flags: ['unstable_native_nodejs_ts_config'],
  overrideConfig: {
    languageOptions: { parserOptions: { projectService: false } },
    rules: { '@typescript-eslint/no-deprecated': 'off' },
  },
});

const countBoundaryErrors = async ({ file, source, symbol }: ImportCase): Promise<number> => {
  const code = `import { ${symbol} } from '${source}';\n\nexport const probe = ${symbol};\n`;
  const [result] = await eslint.lintText(code, { filePath: join(process.cwd(), file) });
  return result?.messages.filter((message) => message.ruleId === BOUNDARIES_RULE).length ?? 0;
};

const ALLOWED: readonly ImportCase[] = [
  {
    name: 'another shared segment through its public API',
    file: PROBE_FILE.SHARED_API,
    source: '@/shared/config',
    symbol: 'ROUTE',
  },
  {
    name: 'a file of its own segment by relative path',
    file: PROBE_FILE.SHARED_CONFIG,
    source: './routes',
    symbol: 'ROUTE',
  },
];

const FORBIDDEN: readonly ImportCase[] = [
  {
    name: 'a higher layer',
    file: PROBE_FILE.SHARED_API,
    source: '@/app',
    symbol: 'RootLayout',
  },
  {
    name: 'the internals of another segment',
    file: PROBE_FILE.SHARED_API,
    source: '@/shared/config/routes',
    symbol: 'ROUTE',
  },
  {
    name: 'another segment by a relative path that climbs out',
    file: PROBE_FILE.SHARED_API,
    source: '../config',
    symbol: 'ROUTE',
  },
  {
    name: 'its own segment through the @/ barrel',
    file: PROBE_FILE.SHARED_CONFIG,
    source: '@/shared/config',
    symbol: 'ROUTE',
  },
];

describe('FSD import boundaries', () => {
  it.each(ALLOWED)('allows importing $name', async (importCase) => {
    expect(await countBoundaryErrors(importCase)).toBe(0);
  });

  it.each(FORBIDDEN)('rejects importing $name', async (importCase) => {
    expect(await countBoundaryErrors(importCase)).toBe(1);
  });
});
