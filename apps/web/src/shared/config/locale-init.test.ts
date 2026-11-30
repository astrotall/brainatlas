import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';
import { LOCALE_PREFIX, localePath, LOCALIZED_ROUTES } from './locale-paths';
import { LOCALE } from './locales';
import { PUBLIC_DIRECTORY, PUBLIC_FILE } from './public-files';
import { ROUTE } from './routes';
import { STORAGE_KEY } from './storage-keys';

interface Visit {
  pathname?: string;
  search?: string;
  hash?: string;
  saved?: string | null;
  languages?: readonly string[];
  timeZone?: string;
  userAgent?: string;
  isStorageBlocked?: boolean;
}

const BROWSER = 'Mozilla/5.0 (Macintosh) AppleWebKit/537.36 Chrome/140 Safari/537.36';

let script = '';

interface Outcome {
  target: string | null;
  stored: string | null;
}

const run = ({
  pathname = ROUTE.ROOT,
  search = '',
  hash = '',
  saved = null,
  languages = ['en-US', 'en'],
  timeZone = 'America/New_York',
  userAgent = BROWSER,
  isStorageBlocked = false,
}: Visit): Outcome => {
  let target: string | null = null;
  let stored: string | null = null;
  const window = {
    location: {
      pathname,
      search,
      hash,
      replace: (url: string) => {
        target = url;
      },
    },
    navigator: { languages, language: languages[0], userAgent },
    get localStorage() {
      if (isStorageBlocked) {
        throw new Error('SecurityError');
      }
      return {
        getItem: (key: string) => (key === STORAGE_KEY.LANGUAGE ? saved : null),
        setItem: (key: string, value: string) => {
          if (key === STORAGE_KEY.LANGUAGE) {
            stored = value;
          }
        },
      };
    },
  };
  const intl = { DateTimeFormat: () => ({ resolvedOptions: () => ({ timeZone }) }) };
  new Function('window', 'Intl', script)(window, intl);
  return { target, stored };
};

const visit = (input: Visit): string | null => run(input).target;

beforeAll(async () => {
  script = await readFile(join(process.cwd(), PUBLIC_DIRECTORY, PUBLIC_FILE.LOCALE_INIT), 'utf8');
});

describe('locale-init.js', () => {
  it('uses the storage key, the English prefix and every page that has an English version', () => {
    expect(script).toContain(`'${STORAGE_KEY.LANGUAGE}'`);
    expect(script).toContain(`'${LOCALE_PREFIX[LOCALE.EN]}'`);
    const listed = /LOCALIZED_ROUTES = \[(?<list>[^\]]*)\]/u.exec(script)?.groups?.list ?? '';
    expect(listed.split(',').map((item) => item.trim().slice(1, -1))).toEqual([
      ...LOCALIZED_ROUTES,
    ]);
  });

  it.each(LOCALIZED_ROUTES)('sends a visitor from outside the CIS from %s to English', (route) => {
    expect(visit({ pathname: route })).toBe(localePath(route, LOCALE.EN));
  });

  it('keeps the query and the anchor', () => {
    expect(visit({ pathname: ROUTE.WORKBOOK, search: '?t=2', hash: '#notes' })).toBe(
      '/en/workbook?t=2#notes',
    );
  });

  it('handles a trailing slash', () => {
    expect(visit({ pathname: '/library/' })).toBe('/en/library');
  });

  it.each([['ru-RU'], ['uk'], ['kk-KZ'], ['be'], ['hy-AM'], ['ro-MD']])(
    'keeps Russian for a browser in %s',
    (language) => {
      expect(visit({ languages: ['en-US', language] })).toBeNull();
    },
  );

  it.each(['Europe/Moscow', 'Asia/Almaty', 'Europe/Minsk', 'Asia/Tashkent', 'Europe/Kyiv'])(
    'keeps Russian for an English browser in the %s time zone',
    (timeZone) => {
      expect(visit({ timeZone })).toBeNull();
    },
  );

  it.each([['ro-RO'], ['kab'], ['uzz'], ['en-RU']])(
    'does not mistake %s for a CIS language',
    (language) => {
      expect(visit({ languages: [language] })).toBe('/en');
    },
  );

  it('follows a saved English choice even inside the CIS', () => {
    expect(visit({ saved: LOCALE.EN, languages: ['ru-RU'], timeZone: 'Europe/Moscow' })).toBe(
      '/en',
    );
  });

  it('follows a saved Russian choice even outside the CIS', () => {
    expect(visit({ saved: LOCALE.RU })).toBeNull();
  });

  it.each([ROUTE.ATLAS, '/en', '/en/workbook', '/api/reviews', '/nope', '/workbook.html'])(
    'leaves %s alone',
    (pathname) => {
      expect(visit({ pathname })).toBeNull();
    },
  );

  it.each([
    'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)',
    'Mozilla/5.0 (compatible; YandexBot/3.0)',
    'Mozilla/5.0 (X11; Linux x86_64) HeadlessChrome/140.0',
    'Mozilla/5.0 Chrome-Lighthouse',
  ])('never redirects a crawler: %s', (userAgent) => {
    expect(visit({ userAgent })).toBeNull();
  });

  it('stays on the page without throwing when storage is blocked', () => {
    expect(visit({ isStorageBlocked: true })).toBeNull();
  });

  it.each(['/en', '/en/workbook', '/en/nope'])(
    'remembers English on %s before the page, and its embedded atlas, renders',
    (pathname) => {
      expect(run({ pathname, saved: LOCALE.RU })).toEqual({ target: null, stored: LOCALE.EN });
    },
  );

  it('remembers Russian when a visitor stays on a Russian page', () => {
    expect(run({ languages: ['ru-RU'] })).toEqual({ target: null, stored: LOCALE.RU });
  });

  it('leaves the choice to the English page when it redirects', () => {
    expect(run({})).toEqual({ target: '/en', stored: null });
  });

  it('remembers nothing for a crawler or an unknown page', () => {
    expect(run({ userAgent: 'Googlebot/2.1' }).stored).toBeNull();
    expect(run({ pathname: '/nope' }).stored).toBeNull();
  });
});
