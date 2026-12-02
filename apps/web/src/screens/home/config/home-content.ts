import { WORKBOOK_TOPIC } from '@/shared/config';

export const HOME_TOPICS = [
  { id: 'neuron', lesson: WORKBOOK_TOPIC.NEURON },
  { id: 'synapses', lesson: WORKBOOK_TOPIC.SYNAPSE },
  { id: 'anatomy', lesson: WORKBOOK_TOPIC.BRAIN_STRUCTURE },
  { id: 'senses', lesson: WORKBOOK_TOPIC.SENSES },
  { id: 'memory', lesson: WORKBOOK_TOPIC.MEMORY },
  { id: 'sleep', lesson: WORKBOOK_TOPIC.SLEEP },
] as const;

export const NEXT_TOPIC_IDS = [
  'spinalCord',
  'sensorySystems',
  'hormones',
  'muscles',
  'genetics',
  'methods',
] as const;

export const ATLAS_STEP_IDS = ['find', 'understand', 'connect', 'check'] as const;

export const ATLAS_STATS = [
  { id: 'structures', value: '28' },
  { id: 'processes', value: '13' },
  { id: 'neurotransmitters', value: '9' },
] as const;

export const REVIEWS_SHOWN = 6;

export const REVIEW_SKELETONS = 3;

export const ATLAS_CANVAS_ID = 'brain3d';

export const ATLAS_EMBED_TIMEOUT_MS = 10_000;
