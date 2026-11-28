import { PHASE_DEVELOPMENT_SERVER, PHASE_PRODUCTION_BUILD, PHASE_TEST } from 'next/constants';
import { unstable_getResponseFromNextConfig } from 'next/experimental/testing/server';
import { describe, expect, it } from 'vitest';
import nextConfig from '../../../next.config';
import { PUBLIC_FILES, toPublicPath } from './public-files';
import { LEGACY_REWRITES, ROUTE } from './routes';
import { ALL_PATHS, TURNSTILE_ROUTES } from './security-headers';

const BASE_URL = 'http://localhost';

const CSP = 'Content-Security-Policy';

const TURNSTILE_ORIGIN = 'https://challenges.cloudflare.com';

const TURNSTILE_DIRECTIVES: readonly string[] = ['script-src', 'frame-src'];

const BASE_POLICY =
  "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'";

const TURNSTILE_POLICY =
  "default-src 'none'; script-src 'self' 'unsafe-inline' https://challenges.cloudflare.com; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; frame-src 'self' https://challenges.cloudflare.com; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'";

const REQUIRED_HEADERS: readonly string[] = [
  'Content-Security-Policy',
  'X-Frame-Options',
  'X-Content-Type-Options',
  'Referrer-Policy',
  'Permissions-Policy',
  'Strict-Transport-Security',
];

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

const ALLOWED_SOURCES: readonly string[] = [
  "'none'",
  "'self'",
  "'unsafe-inline'",
  "'unsafe-eval'",
  'data:',
];

const REQUEST_URLS: readonly string[] = [
  '/',
  '/index',
  '/index.html',
  '/workbook',
  '/workbook/',
  '/workbook.html',
  '/WORKBOOK',
  '/kira',
  '/kira.html',
  '/mozg-3d-atlas-2',
  '/mozg-3d-atlas-2.html?embed=1&mode=p:memory&v=5',
  '/atlas-preview.jpg',
  '/ATLAS-PREVIEW.JPG',
  '/LICENSE-freesurfer.txt',
  '/LICENSE-atlas-data.txt',
  '/_next/static/chunks/app.css',
  '/api',
  '/api/health',
  '/api/docs',
  '/api/reviews?lang=ru',
  '/api/index?__path=reviews',
  '/missing',
  '/missing/deeply/nested.html',
  '/README.md',
  '/.env',
  '/%D0%BC%D0%BE%D0%B7%D0%B3',
  '/a%20b?x=%3Cscript%3E',
];

const WIDGET_URLS: readonly string[] = [
  '/',
  '/?lang=en',
  '/index',
  '/index?lang=en',
  '/index.html',
  '/index.html?utm_source=a#resources',
];

const PLAIN_URLS: readonly string[] = [
  ...new Set([
    ...REQUEST_URLS.filter((url) => !WIDGET_URLS.includes(url)),
    ...PUBLIC_FILES.map(toPublicPath).filter((path) => !TURNSTILE_ROUTES.includes(path)),
    ...LEGACY_REWRITES.map(({ source }) => source).filter(
      (source) => !TURNSTILE_ROUTES.includes(source),
    ),
    '/index.htm',
    '/index.htmlx',
    '/indexXhtml',
    '/index_html',
    '/index%2Ehtml',
    '/index.html/extra',
    '/index/extra',
    '/nested/index',
    '/nested/index.html',
    '/api/index',
    '/api/index.html',
    '/api/reviews',
    '/_next/static/chunks/index.js',
    '/missing?from=/index',
  ]),
];

const loadHeaderRules = async (phase: string) => (await nextConfig(phase).headers?.()) ?? [];

const loadSecurityHeaders = async (phase: string): Promise<ReadonlyMap<string, string>> => {
  const rules = await loadHeaderRules(phase);
  const catchAll = rules.filter((rule) => rule.source === ALL_PATHS);

  return new Map(catchAll.flatMap((rule) => rule.headers.map(({ key, value }) => [key, value])));
};

const parsePolicy = (policy: string): [string, string[]][] =>
  policy.split(';').map((directive) => {
    const [name = '', ...sources] = directive.trim().split(/\s+/);

    return [name, sources];
  });

const directiveEntries = async (phase: string): Promise<[string, string[]][]> =>
  parsePolicy((await loadSecurityHeaders(phase)).get(CSP) ?? '');

const responseHeadersOf = async (url: string): Promise<Headers> => {
  const response = await unstable_getResponseFromNextConfig({
    url: `${BASE_URL}${url}`,
    nextConfig,
  });

  return response.headers;
};

const loadRoutePolicies = async (phase: string): Promise<[string, string][]> =>
  (await loadHeaderRules(phase)).flatMap((rule) =>
    rule.headers
      .filter(({ key }) => key.toLowerCase() === CSP.toLowerCase())
      .map(({ value }): [string, string] => [rule.source, value]),
  );

const loadDirectives = async (phase: string): Promise<ReadonlyMap<string, string[]>> =>
  new Map(await directiveEntries(phase));

const loadFeatures = async (): Promise<ReadonlyMap<string, string>> => {
  const policy =
    (await loadSecurityHeaders(PHASE_PRODUCTION_BUILD)).get('Permissions-Policy') ?? '';

  return new Map(
    policy.split(',').map((entry) => {
      const [feature = '', allowList = ''] = entry.trim().split('=');

      return [feature, allowList];
    }),
  );
};

describe('security headers', () => {
  it.each(REQUIRED_HEADERS)('sends %s on every path', async (header) => {
    expect((await loadSecurityHeaders(PHASE_PRODUCTION_BUILD)).get(header)).toBeTruthy();
  });

  it.each(REQUEST_URLS)('matches every required header for %s', async (url) => {
    const response = await unstable_getResponseFromNextConfig({
      url: `${BASE_URL}${url}`,
      nextConfig,
    });

    expect(REQUIRED_HEADERS.filter((header) => !response.headers.has(header))).toEqual([]);
  });

  it('lets a narrower rule override only the CSP, and only on the widget routes', async () => {
    const rules = await loadHeaderRules(PHASE_PRODUCTION_BUILD);
    const requiredKeys = REQUIRED_HEADERS.map((header) => header.toLowerCase());
    const overrides = rules
      .filter((rule) => rule.source !== ALL_PATHS)
      .flatMap((rule) =>
        rule.headers
          .filter(({ key }) => requiredKeys.includes(key.toLowerCase()))
          .map(({ key }) => [rule.source, key]),
      );

    expect(overrides).toEqual(TURNSTILE_ROUTES.map((route) => [route, CSP]));
    expect(rules.filter((rule) => rule.source === ALL_PATHS)).toHaveLength(1);
  });

  it('does not advertise the framework', () => {
    expect(nextConfig(PHASE_PRODUCTION_BUILD).poweredByHeader).toBe(false);
  });

  it('keeps HSTS long and limited to this host', async () => {
    const hsts = (await loadSecurityHeaders(PHASE_PRODUCTION_BUILD)).get(
      'Strict-Transport-Security',
    );

    expect(hsts).toBe('max-age=31536000');
  });

  it('forbids framing by other origins, sniffing and referrers', async () => {
    const headers = await loadSecurityHeaders(PHASE_PRODUCTION_BUILD);

    expect(headers.get('X-Frame-Options')).toBe('SAMEORIGIN');
    expect(headers.get('X-Content-Type-Options')).toBe('nosniff');
    expect(headers.get('Referrer-Policy')).toBe('no-referrer');
  });

  it('allows only fullscreen, and only for this origin', async () => {
    const features = await loadFeatures();
    const allowed = [...features].filter(([, allowList]) => allowList !== '()');

    expect(allowed).toEqual([['fullscreen', '(self)']]);
  });

  it.each(DENIED_FEATURES)('denies %s', async (feature) => {
    expect((await loadFeatures()).get(feature)).toBe('()');
  });
});

describe('content security policy', () => {
  it('names each directive once, because browsers ignore a repeated one', async () => {
    const names = (await directiveEntries(PHASE_PRODUCTION_BUILD)).map(([name]) => name);

    expect(new Set(names).size).toBe(names.length);
  });

  const EXPECTED_DIRECTIVES: ReadonlyArray<readonly [string, readonly string[]]> = [
    ['default-src', ["'none'"]],
    ['script-src', ["'self'", "'unsafe-inline'"]],
    ['style-src', ["'self'", "'unsafe-inline'"]],
    ['img-src', ["'self'", 'data:']],
    ['font-src', ["'self'", 'data:']],
    ['connect-src', ["'self'"]],
    ['frame-src', ["'self'"]],
    ['object-src', ["'none'"]],
    ['base-uri', ["'none'"]],
    ['form-action', ["'self'"]],
    ['frame-ancestors', ["'self'"]],
  ];

  it('declares no directive beyond the expected ones', async () => {
    const names = [...(await loadDirectives(PHASE_PRODUCTION_BUILD)).keys()];

    expect(names).toEqual(EXPECTED_DIRECTIVES.map(([name]) => name));
  });

  it.each(EXPECTED_DIRECTIVES)('sets %s to exactly %j', async (name, sources) => {
    expect((await loadDirectives(PHASE_PRODUCTION_BUILD)).get(name)).toEqual(sources);
  });

  it.each([PHASE_PRODUCTION_BUILD, PHASE_DEVELOPMENT_SERVER])(
    'allows no external origin, scheme wildcard or `*` in %s',
    async (phase) => {
      const sources = [...(await loadDirectives(phase)).values()].flat();

      expect(sources.filter((source) => !ALLOWED_SOURCES.includes(source))).toEqual([]);
      expect(sources.join(' ')).not.toMatch(/\*|cdnjs|https?:|wss?:|blob:/);
    },
  );

  it.each([PHASE_PRODUCTION_BUILD, PHASE_TEST, 'phase-production-server', 'phase-export', ''])(
    "never allows 'unsafe-eval' in %j",
    async (phase) => {
      const sources = [...(await loadDirectives(phase)).values()].flat();

      expect(sources).not.toContain("'unsafe-eval'");
    },
  );

  it("adds 'unsafe-eval' to script-src, and nothing else, under next dev", async () => {
    const production = await loadDirectives(PHASE_PRODUCTION_BUILD);
    const development = await loadDirectives(PHASE_DEVELOPMENT_SERVER);

    expect([...development]).toEqual(
      [...production].map(([name, sources]) => [
        name,
        name === 'script-src' ? [...sources, "'unsafe-eval'"] : sources,
      ]),
    );
  });
});

describe('turnstile content security policy', () => {
  it('is limited to the three URLs of the page that hosts the review form', () => {
    expect(TURNSTILE_ROUTES).toEqual(['/', '/index', '/index.html']);
  });

  it('covers every URL that serves the home page', () => {
    const homePath = LEGACY_REWRITES.find(({ source }) => source === ROUTE.HOME)?.destination;
    const homeSources = LEGACY_REWRITES.filter(({ destination }) => destination === homePath).map(
      ({ source }) => source,
    );

    expect([...TURNSTILE_ROUTES].sort()).toEqual([...homeSources, homePath].sort());
  });

  it.each(WIDGET_URLS)('sends %s the extended policy', async (url) => {
    expect((await responseHeadersOf(url)).get(CSP)).toBe(TURNSTILE_POLICY);
  });

  it.each(PLAIN_URLS)('sends %s the unchanged policy', async (url) => {
    expect((await responseHeadersOf(url)).get(CSP)).toBe(BASE_POLICY);
  });

  it.each(TURNSTILE_ROUTES)('changes no other security header on %s', async (route) => {
    const widget = await responseHeadersOf(route);
    const plain = await responseHeadersOf(ROUTE.WORKBOOK);
    const others = REQUIRED_HEADERS.filter((header) => header !== CSP);

    expect(others.map((header) => widget.get(header))).toEqual(
      others.map((header) => plain.get(header)),
    );
  });

  it.each([PHASE_PRODUCTION_BUILD, PHASE_DEVELOPMENT_SERVER])(
    'adds the Turnstile origin to script-src and frame-src, and nothing else, in %s',
    async (phase) => {
      const base = await directiveEntries(phase);
      const expected = base.map(([name, sources]) => [
        name,
        TURNSTILE_DIRECTIVES.includes(name) ? [...sources, TURNSTILE_ORIGIN] : sources,
      ]);
      const overrides = (await loadRoutePolicies(phase)).filter(([source]) => source !== ALL_PATHS);

      expect(overrides.map(([source, policy]) => [source, parsePolicy(policy)])).toEqual(
        TURNSTILE_ROUTES.map((route) => [route, expected]),
      );
    },
  );

  it.each([PHASE_PRODUCTION_BUILD, PHASE_DEVELOPMENT_SERVER])(
    'never adds a wildcard or an http: source to any policy in %s',
    async (phase) => {
      const policies = await loadRoutePolicies(phase);
      const sources = policies.flatMap(([, policy]) =>
        parsePolicy(policy).flatMap(([, values]) => values),
      );

      expect(policies).toHaveLength(TURNSTILE_ROUTES.length + 1);
      expect(
        sources.filter((source) => ![...ALLOWED_SOURCES, TURNSTILE_ORIGIN].includes(source)),
      ).toEqual([]);
      expect(sources.join(' ')).not.toMatch(/\*|http:|wss?:|blob:/);
    },
  );

  it("never allows 'unsafe-eval' in any production policy", async () => {
    for (const [, policy] of await loadRoutePolicies(PHASE_PRODUCTION_BUILD)) {
      expect(policy).not.toContain("'unsafe-eval'");
    }
  });
});
