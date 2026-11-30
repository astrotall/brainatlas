import type { NextConfig } from 'next';
import { PHASE_DEVELOPMENT_SERVER } from 'next/constants';
import {
  buildCacheHeaderRules,
  buildRewrites,
  buildSecurityHeaderRule,
  buildTurnstileHeaderRules,
  LEGACY_REDIRECTS,
} from './src/shared/config';

const nextConfig = (phase: string): NextConfig => {
  const isDevelopmentServer = phase === PHASE_DEVELOPMENT_SERVER;
  const isLocalDevelopment = isDevelopmentServer && process.env.NODE_ENV === 'development';

  return {
    poweredByHeader: false,
    agentRules: false,
    experimental: { globalNotFound: true },
    images: {
      unoptimized: true,
      localPatterns: [{ pathname: '/__image-optimizer-disabled__', search: '' }],
    },
    headers: () =>
      Promise.resolve([
        buildSecurityHeaderRule({ isDevelopment: isDevelopmentServer }),
        ...buildTurnstileHeaderRules({ isDevelopment: isDevelopmentServer }),
        ...buildCacheHeaderRules(),
      ]),
    redirects: () => Promise.resolve([...LEGACY_REDIRECTS]),
    rewrites: () => Promise.resolve(buildRewrites({ isLocalDevelopment })),
  };
};

export default nextConfig;
