export const HOME_TOPIC_IDS = [
  'neuron',
  'synapses',
  'anatomy',
  'senses',
  'memory',
  'sleep',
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

export const REVIEWS_SHOWN = 12;

export const REVIEW_SKELETONS = 3;

export const ATLAS_CANVAS_ID = 'brain3d';

export const ATLAS_EMBED_TIMEOUT_MS = 10_000;

export const ATLAS_PREVIEW_SIZE = { width: 880, height: 632 } as const;
