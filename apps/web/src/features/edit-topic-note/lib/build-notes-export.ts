export interface NoteEntry {
  title: string;
  note: string;
}

const TITLE_UNDERLINE = '=';
const ENTRY_SEPARATOR = '\n\n';

export const buildNotesExport = (entries: readonly NoteEntry[], emptyText: string): string => {
  const written = entries
    .map((entry) => ({ title: entry.title, note: entry.note.trim() }))
    .filter((entry) => entry.note !== '');
  if (written.length === 0) {
    return emptyText;
  }
  return written
    .map((entry) => `${entry.title}\n${TITLE_UNDERLINE.repeat(entry.title.length)}\n${entry.note}`)
    .join(ENTRY_SEPARATOR);
};
