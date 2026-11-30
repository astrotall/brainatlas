import { localePath, splitLocalePath } from '@/shared/config';
import type { Locale } from '@/shared/config';

export interface CurrentLocation {
  pathname: string;
  search: string;
  hash: string;
}

export const switchLocaleHref = (location: CurrentLocation, locale: Locale): string =>
  `${localePath(splitLocalePath(location.pathname).path, locale)}${location.search}${location.hash}`;
