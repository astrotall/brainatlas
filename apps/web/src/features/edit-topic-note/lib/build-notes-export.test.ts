import { describe, expect, it } from 'vitest';
import { buildNotesExport } from './build-notes-export';

const EMPTY = 'Заметок пока нет.';

describe('buildNotesExport', () => {
  it('writes each note under its underlined title', () => {
    expect(
      buildNotesExport(
        [
          { title: 'Сон', note: 'REM' },
          { title: 'Память', note: '  гиппокамп\nконсолидация  ' },
        ],
        EMPTY,
      ),
    ).toBe('Сон\n===\nREM\n\nПамять\n======\nгиппокамп\nконсолидация');
  });

  it('skips topics whose note is blank', () => {
    expect(
      buildNotesExport(
        [
          { title: 'A', note: ' \n\t' },
          { title: 'B', note: 'b' },
        ],
        EMPTY,
      ),
    ).toBe('B\n=\nb');
  });

  it.each([[[]], [[{ title: 'A', note: '' }]]])(
    'writes the empty text when nothing is noted',
    (entries) => {
      expect(buildNotesExport(entries, EMPTY)).toBe(EMPTY);
    },
  );
});
