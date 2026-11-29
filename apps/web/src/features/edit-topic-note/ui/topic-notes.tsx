'use client';

import { useState } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { topicNote, useWorkbookStore, WORKBOOK_TOPICS } from '@/entities/workbook';
import type { WorkbookTopicId } from '@/entities/workbook';
import { Button, BUTTON_SIZE, BUTTON_VARIANT, TextArea } from '@/shared/ui';
import { NOTES_EXPORT_FILE_NAME } from '../config/notes-export';
import { buildNotesExport } from '../lib/build-notes-export';
import { downloadTextFile } from '../lib/download-text-file';

const TITLE_ID = 'topic-notes-title';
const FIELD_ID = 'topic-notes';
const NOTE_ROWS = 7;

const NOTE_STATUS = {
  IDLE: 'idle',
  SAVED: 'saved',
  CLEARED: 'cleared',
} as const;

type NoteStatus = (typeof NOTE_STATUS)[keyof typeof NOTE_STATUS];

export interface TopicNotesProps {
  topicId: WorkbookTopicId;
}

export const TopicNotes = ({ topicId }: TopicNotesProps): ReactNode => {
  const { t } = useTranslation('workbook');
  const note = useWorkbookStore((state) => topicNote(state.progress, topicId));
  const isSaveFailed = useWorkbookStore((state) => state.isSaveFailed);
  const setNote = useWorkbookStore((state) => state.setNote);
  const clearNote = useWorkbookStore((state) => state.clearNote);
  const [status, setStatus] = useState<NoteStatus>(NOTE_STATUS.IDLE);

  const statusText = isSaveFailed
    ? t('notes.saveFailed')
    : {
        [NOTE_STATUS.IDLE]: t('notes.autosave'),
        [NOTE_STATUS.SAVED]: t('notes.saved'),
        [NOTE_STATUS.CLEARED]: t('notes.cleared'),
      }[status];

  const exportNotes = (): void => {
    const { progress } = useWorkbookStore.getState();
    const entries = WORKBOOK_TOPICS.map((topic) => ({
      title: t(`topics.${topic.id}.title`),
      note: topicNote(progress, topic.id),
    }));
    downloadTextFile(NOTES_EXPORT_FILE_NAME, buildNotesExport(entries, t('notes.exportEmpty')));
  };

  return (
    <section
      aria-labelledby={TITLE_ID}
      className="flex flex-col gap-4 rounded-panel border border-line p-5 md:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 id={TITLE_ID} className="m-0 text-heading font-extrabold tracking-heading">
          {t('notes.title')}
        </h3>
        <div className="flex flex-wrap gap-2">
          <Button variant={BUTTON_VARIANT.OUTLINE} size={BUTTON_SIZE.SMALL} onClick={exportNotes}>
            {t('notes.export')}
          </Button>
          <Button
            variant={BUTTON_VARIANT.OUTLINE}
            size={BUTTON_SIZE.SMALL}
            onClick={() => {
              if (window.confirm(t('notes.confirmClear'))) {
                clearNote(topicId);
                setStatus(NOTE_STATUS.CLEARED);
              }
            }}
          >
            {t('notes.clear')}
          </Button>
        </div>
      </div>
      <TextArea
        id={FIELD_ID}
        label={t('notes.label')}
        placeholder={t('notes.placeholder')}
        rows={NOTE_ROWS}
        value={note}
        onChange={(event) => {
          setNote(topicId, event.target.value);
          setStatus(NOTE_STATUS.SAVED);
        }}
      />
      <p aria-live="polite" className="m-0 min-h-6 text-small text-muted">
        {statusText}
      </p>
    </section>
  );
};
