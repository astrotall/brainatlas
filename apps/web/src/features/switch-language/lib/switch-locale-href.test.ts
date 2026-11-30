import { describe, expect, it } from 'vitest';
import { LOCALE } from '@/shared/config';
import { switchLocaleHref } from './switch-locale-href';

const at = (pathname: string, search = '', hash = '') => ({ pathname, search, hash });

describe('switchLocaleHref', () => {
  it.each([
    [at('/'), LOCALE.EN, '/en'],
    [at('/en'), LOCALE.RU, '/'],
    [at('/workbook', '?t=1', '#notes'), LOCALE.EN, '/en/workbook?t=1#notes'],
    [at('/en/licenses/freesurfer'), LOCALE.RU, '/licenses/freesurfer'],
    [at('/', '', '#reviews'), LOCALE.EN, '/en#reviews'],
    [at('/en/library'), LOCALE.EN, '/en/library'],
  ])('sends %j to %s as %s', (location, locale, expected) => {
    expect(switchLocaleHref(location, locale)).toBe(expected);
  });
});
