import { ROUTE } from './routes';

export const WORKBOOK_TOPIC = {
  NEURON: 'neuron',
  ACTION_POTENTIAL: 'action-potential',
  SYNAPSE: 'synapse',
  BRAIN_STRUCTURE: 'brain-structure',
  SENSES: 'senses',
  MOVEMENT: 'movement',
  MEMORY: 'memory',
  SLEEP: 'sleep',
  HORMONES: 'hormones',
  RESEARCH: 'research',
} as const;

export type WorkbookTopicId = (typeof WORKBOOK_TOPIC)[keyof typeof WORKBOOK_TOPIC];

export const toTopicAnchor = (topicId: WorkbookTopicId): string => `#${topicId}`;

export const workbookTopicPath = (topicId: WorkbookTopicId): string =>
  `${ROUTE.WORKBOOK}${toTopicAnchor(topicId)}`;
