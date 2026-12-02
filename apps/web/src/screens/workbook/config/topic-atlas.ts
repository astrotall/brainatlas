import { WORKBOOK_TOPIC } from '@/entities/workbook';
import type { WorkbookTopicId } from '@/entities/workbook';

export const TOPIC_ATLAS_MODE: Readonly<Partial<Record<WorkbookTopicId, string>>> = {
  [WORKBOOK_TOPIC.SYNAPSE]: 'c:glutamate',
  [WORKBOOK_TOPIC.BRAIN_STRUCTURE]: 'overview',
  [WORKBOOK_TOPIC.SENSES]: 'p:vision',
  [WORKBOOK_TOPIC.MOVEMENT]: 'p:movement',
  [WORKBOOK_TOPIC.MEMORY]: 'p:memory',
  [WORKBOOK_TOPIC.SLEEP]: 'p:sleep',
  [WORKBOOK_TOPIC.HORMONES]: 'p:stress',
};
