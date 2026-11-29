import {
  PHASE_DEVELOPMENT_SERVER,
  PHASE_PRODUCTION_BUILD,
  PHASE_PRODUCTION_SERVER,
  PHASE_TEST,
} from 'next/constants';
import { hasLocalMatch } from 'next/dist/shared/lib/match-local-pattern';
import { describe, expect, it } from 'vitest';
import nextConfig from '../../../next.config';
import { PUBLIC_FILES, toPublicPath } from './public-files';

const PHASES: readonly string[] = [
  PHASE_PRODUCTION_BUILD,
  PHASE_PRODUCTION_SERVER,
  PHASE_DEVELOPMENT_SERVER,
  PHASE_TEST,
];

describe('image optimization', () => {
  it.each(PHASES)(
    'stays disabled, allows one unused local path and no remote source in phase %j',
    (phase) => {
      expect(nextConfig(phase).images).toEqual({
        unoptimized: true,
        localPatterns: [{ pathname: '/__image-optimizer-disabled__', search: '' }],
      });
    },
  );

  it.each(PUBLIC_FILES.map(toPublicPath))('gives the optimizer no access to %s', (path) => {
    const { images } = nextConfig(PHASE_PRODUCTION_BUILD);

    expect(hasLocalMatch(images?.localPatterns, path)).toBe(false);
  });
});

describe('agent rules', () => {
  it.each(PHASES)('keep next dev from writing AGENTS.md in phase %j', (phase) => {
    expect(nextConfig(phase).agentRules).toBe(false);
  });
});
