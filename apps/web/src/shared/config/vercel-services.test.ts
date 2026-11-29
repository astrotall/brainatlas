import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';
import { z } from 'zod';
import { API_PREFIX } from './routes';

const REPO_ROOT = join(process.cwd(), '..', '..');
const WEB_ROOT = 'apps/web/';
const BACKEND_ROOT = 'apps/backend/';
const CATCH_ALL = '/(.*)';

const serviceSchema = z.object({
  root: z.string(),
  framework: z.string(),
  entrypoint: z.string().optional(),
});

const vercelSchema = z.object({
  services: z.record(z.string(), serviceSchema),
  rewrites: z.array(
    z.object({ source: z.string(), destination: z.object({ service: z.string() }) }),
  ),
});

type VercelConfig = z.infer<typeof vercelSchema>;

let config: VercelConfig = { services: {}, rewrites: [] };

const serviceAt = (root: string): [string, z.infer<typeof serviceSchema>] | undefined =>
  Object.entries(config.services).find(([, service]) => service.root === root);

const targetOf = (path: string): string | undefined =>
  config.rewrites.find(({ source }) =>
    new RegExp(`^${source.replaceAll('(.*)', '.*')}$`, 'u').test(path),
  )?.destination.service;

beforeAll(async () => {
  config = vercelSchema.parse(JSON.parse(await readFile(join(REPO_ROOT, 'vercel.json'), 'utf8')));
});

describe('vercel.json services', () => {
  it('builds the site with Next.js and the API with FastAPI', () => {
    expect(serviceAt(WEB_ROOT)?.[1].framework).toBe('nextjs');
    expect(serviceAt(BACKEND_ROOT)?.[1].framework).toBe('fastapi');
    expect(Object.keys(config.services)).toHaveLength(2);
  });

  it('points the backend entrypoint at the module that builds the app', async () => {
    const entrypoint = serviceAt(BACKEND_ROOT)?.[1].entrypoint ?? '';
    const [module = '', variable = ''] = entrypoint.split(':');
    const source = await readFile(
      join(REPO_ROOT, BACKEND_ROOT, `${module.replaceAll('.', '/')}.py`),
      'utf8',
    );

    expect(source).toMatch(new RegExp(`^${variable} = create_app\\(\\)$`, 'mu'));
  });

  it.each([
    API_PREFIX,
    `${API_PREFIX}/reviews`,
    `${API_PREFIX}/telegram/webhook`,
    `${API_PREFIX}/`,
  ])('sends %s to the backend', (path) => {
    expect(targetOf(path)).toBe(serviceAt(BACKEND_ROOT)?.[0]);
  });

  it.each(['/', '/workbook', '/apiary', '/api-docs', '/mozg-3d-atlas-2.html', '/index.html'])(
    'sends %s to the site',
    (path) => {
      expect(targetOf(path)).toBe(serviceAt(WEB_ROOT)?.[0]);
    },
  );

  it('keeps the catch-all last so it never shadows the API', () => {
    expect(config.rewrites.at(-1)?.source).toBe(CATCH_ALL);
    expect(config.rewrites.filter(({ source }) => source === CATCH_ALL)).toHaveLength(1);
  });
});
