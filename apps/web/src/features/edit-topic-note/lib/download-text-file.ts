import { NOTES_EXPORT_MIME_TYPE, OBJECT_URL_LIFETIME_MS } from '../config/notes-export';

export const downloadTextFile = (fileName: string, content: string): void => {
  const url = URL.createObjectURL(new Blob([content], { type: NOTES_EXPORT_MIME_TYPE }));
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  window.setTimeout(() => {
    URL.revokeObjectURL(url);
  }, OBJECT_URL_LIFETIME_MS);
};
