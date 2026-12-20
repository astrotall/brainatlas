import { localePath } from './locale-paths';
import { LOCALES } from './locales';
import { ROUTE } from './routes';
import { TURNSTILE_ORIGIN } from './turnstile';

export interface ResponseHeader {
  key: string;
  value: string;
}

export interface HeaderRule {
  source: string;
  headers: ResponseHeader[];
}

export interface SecurityHeadersOptions {
  readonly isDevelopment: boolean;
}

export const ALL_PATHS = '/:path*';

const TURNSTILE_PAGES: readonly string[] = [ROUTE.ROOT, ROUTE.PSYCHOLOGIST];

export const TURNSTILE_ROUTES: readonly string[] = TURNSTILE_PAGES.flatMap((page) =>
  LOCALES.map((locale) => localePath(page, locale)),
);

const CSP_HEADER = 'Content-Security-Policy';

const CSP_SOURCE = {
  NONE: "'none'",
  SELF: "'self'",
  UNSAFE_INLINE: "'unsafe-inline'",
  UNSAFE_EVAL: "'unsafe-eval'",
  DATA: 'data:',
  TURNSTILE: TURNSTILE_ORIGIN,
} as const;

type CspSource = (typeof CSP_SOURCE)[keyof typeof CSP_SOURCE];

type CspDirective = readonly [name: string, sources: readonly CspSource[]];

const HSTS_MAX_AGE_SECONDS = 31_536_000;

const ALLOWED_FEATURES: readonly string[] = ['fullscreen'];

const DENIED_FEATURES: readonly string[] = [
  'accelerometer',
  'autoplay',
  'bluetooth',
  'camera',
  'clipboard-read',
  'clipboard-write',
  'display-capture',
  'encrypted-media',
  'geolocation',
  'gyroscope',
  'hid',
  'magnetometer',
  'microphone',
  'midi',
  'payment',
  'picture-in-picture',
  'publickey-credentials-get',
  'screen-wake-lock',
  'serial',
  'usb',
  'xr-spatial-tracking',
];

const scriptSources = ({ isDevelopment }: SecurityHeadersOptions): readonly CspSource[] => {
  const sources = [CSP_SOURCE.SELF, CSP_SOURCE.UNSAFE_INLINE];

  return isDevelopment ? [...sources, CSP_SOURCE.UNSAFE_EVAL] : sources;
};

const contentSecurityPolicy = (
  options: SecurityHeadersOptions,
  widgetSources: readonly CspSource[] = [],
): ResponseHeader => {
  const directives: readonly CspDirective[] = [
    ['default-src', [CSP_SOURCE.NONE]],
    ['script-src', [...scriptSources(options), ...widgetSources]],
    ['style-src', [CSP_SOURCE.SELF, CSP_SOURCE.UNSAFE_INLINE]],
    ['img-src', [CSP_SOURCE.SELF, CSP_SOURCE.DATA]],
    ['font-src', [CSP_SOURCE.SELF, CSP_SOURCE.DATA]],
    ['connect-src', [CSP_SOURCE.SELF]],
    ['frame-src', [CSP_SOURCE.SELF, ...widgetSources]],
    ['object-src', [CSP_SOURCE.NONE]],
    ['base-uri', [CSP_SOURCE.NONE]],
    ['form-action', [CSP_SOURCE.SELF]],
    ['frame-ancestors', [CSP_SOURCE.SELF]],
  ];

  const value = directives.map(([name, sources]) => [name, ...sources].join(' ')).join('; ');

  return { key: CSP_HEADER, value };
};

const permissionsPolicy = (): string =>
  [
    ...ALLOWED_FEATURES.map((feature) => `${feature}=(self)`),
    ...DENIED_FEATURES.map((feature) => `${feature}=()`),
  ].join(', ');

export const buildSecurityHeaderRule = (options: SecurityHeadersOptions): HeaderRule => ({
  source: ALL_PATHS,
  headers: [
    contentSecurityPolicy(options),
    { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
    { key: 'X-Content-Type-Options', value: 'nosniff' },
    { key: 'Referrer-Policy', value: 'no-referrer' },
    { key: 'Permissions-Policy', value: permissionsPolicy() },
    { key: 'Strict-Transport-Security', value: `max-age=${HSTS_MAX_AGE_SECONDS}` },
  ],
});

export const buildTurnstileHeaderRules = (options: SecurityHeadersOptions): HeaderRule[] =>
  TURNSTILE_ROUTES.map((source) => ({
    source,
    headers: [contentSecurityPolicy(options, [CSP_SOURCE.TURNSTILE])],
  }));
