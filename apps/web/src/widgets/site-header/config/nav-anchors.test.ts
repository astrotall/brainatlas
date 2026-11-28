import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';
import { PUBLIC_DIRECTORY, PUBLIC_FILE, ROUTE, SECTION_ID } from '@/shared/config';
import type { SectionId } from '@/shared/config';
import { buildNavItems } from './nav-items';

const ANCHOR_PREFIX = `${ROUTE.HOME}#`;

const SECTIONS_AWAITING_NEW_HOME: readonly SectionId[] = [SECTION_ID.REVIEWS];

const linkedSections = buildNavItems(false)
  .filter(({ href }) => href.startsWith(ANCHOR_PREFIX))
  .map(({ href }) => href.slice(ANCHOR_PREFIX.length));

const isAwaitingNewHome = (id: string): boolean =>
  SECTIONS_AWAITING_NEW_HOME.some((section) => section === id);

let legacyHome = '';

const hasSection = (id: string): boolean => new RegExp(`id=["']${id}["']`).test(legacyHome);

beforeAll(async () => {
  legacyHome = await readFile(join(process.cwd(), PUBLIC_DIRECTORY, PUBLIC_FILE.HOME), 'utf8');
});

describe('header links into the legacy home page', () => {
  it.each(linkedSections.filter((id) => !isAwaitingNewHome(id)))(
    'points at the #%s section the legacy page has',
    (id) => {
      expect(hasSection(id)).toBe(true);
    },
  );

  it.each(SECTIONS_AWAITING_NEW_HOME)(
    'still waits for the new home page to add #%s; drop it from the list once the section exists',
    (id) => {
      expect(linkedSections).toContain(id);
      expect(hasSection(id)).toBe(false);
    },
  );
});
