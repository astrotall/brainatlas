import { useEffect } from 'react';
import type { RefObject } from 'react';
import { isWorkbookTopicId, useWorkbookStore } from '@/entities/workbook';
import type { WorkbookTopicId } from '@/entities/workbook';
import { toTopicAnchor } from '@/shared/config';

const HASH_CHANGE = 'hashchange';

const topicInAddress = (): WorkbookTopicId | null => {
  const topicId = window.location.hash.slice(1);
  return isWorkbookTopicId(topicId) ? topicId : null;
};

export const useTopicAddress = (
  lessonRef: RefObject<HTMLElement | null>,
): ((topicId: WorkbookTopicId) => void) => {
  const selectTopic = useWorkbookStore((state) => state.selectTopic);

  useEffect(() => {
    const openFromAddress = (): void => {
      const topicId = topicInAddress();
      if (topicId !== null) {
        selectTopic(topicId);
        lessonRef.current?.scrollIntoView({ block: 'start' });
      }
    };
    openFromAddress();
    window.addEventListener(HASH_CHANGE, openFromAddress);
    return () => {
      window.removeEventListener(HASH_CHANGE, openFromAddress);
    };
  }, [lessonRef, selectTopic]);

  return (topicId) => {
    selectTopic(topicId);
    window.history.replaceState(null, '', toTopicAnchor(topicId));
  };
};
