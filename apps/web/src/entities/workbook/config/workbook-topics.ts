export const WORKBOOK_CATEGORY = {
  CELLS: 'cells',
  SYSTEMS: 'systems',
  FUNCTIONS: 'functions',
  BIOLOGY: 'biology',
} as const;

export type WorkbookCategoryId = (typeof WORKBOOK_CATEGORY)[keyof typeof WORKBOOK_CATEGORY];

export const WORKBOOK_CATEGORIES: readonly WorkbookCategoryId[] = Object.values(WORKBOOK_CATEGORY);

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

export const KEY_IDEA = {
  FIRST: 'k1',
  SECOND: 'k2',
  THIRD: 'k3',
} as const;

export type KeyIdeaId = (typeof KEY_IDEA)[keyof typeof KEY_IDEA];

export const KEY_IDEAS: readonly KeyIdeaId[] = Object.values(KEY_IDEA);

export const TOPIC_QUESTION = {
  FIRST: 'q1',
  SECOND: 'q2',
  THIRD: 'q3',
} as const;

export type TopicQuestionId = (typeof TOPIC_QUESTION)[keyof typeof TOPIC_QUESTION];

export const TOPIC_QUESTIONS: readonly TopicQuestionId[] = Object.values(TOPIC_QUESTION);

export const TOPIC_OPTION = {
  A: 'a',
  B: 'b',
  C: 'c',
} as const;

export type TopicOptionId = (typeof TOPIC_OPTION)[keyof typeof TOPIC_OPTION];

export const TOPIC_OPTIONS: readonly TopicOptionId[] = Object.values(TOPIC_OPTION);

export const CORRECT_TOPIC_OPTION: TopicOptionId = TOPIC_OPTION.A;

export interface WorkbookTopic {
  id: WorkbookTopicId;
  category: WorkbookCategoryId;
}

export const WORKBOOK_TOPICS: readonly WorkbookTopic[] = [
  { id: WORKBOOK_TOPIC.NEURON, category: WORKBOOK_CATEGORY.CELLS },
  { id: WORKBOOK_TOPIC.ACTION_POTENTIAL, category: WORKBOOK_CATEGORY.CELLS },
  { id: WORKBOOK_TOPIC.SYNAPSE, category: WORKBOOK_CATEGORY.CELLS },
  { id: WORKBOOK_TOPIC.BRAIN_STRUCTURE, category: WORKBOOK_CATEGORY.SYSTEMS },
  { id: WORKBOOK_TOPIC.SENSES, category: WORKBOOK_CATEGORY.SYSTEMS },
  { id: WORKBOOK_TOPIC.MOVEMENT, category: WORKBOOK_CATEGORY.SYSTEMS },
  { id: WORKBOOK_TOPIC.MEMORY, category: WORKBOOK_CATEGORY.FUNCTIONS },
  { id: WORKBOOK_TOPIC.SLEEP, category: WORKBOOK_CATEGORY.FUNCTIONS },
  { id: WORKBOOK_TOPIC.HORMONES, category: WORKBOOK_CATEGORY.BIOLOGY },
  { id: WORKBOOK_TOPIC.RESEARCH, category: WORKBOOK_CATEGORY.BIOLOGY },
];

export const DEFAULT_WORKBOOK_TOPIC: WorkbookTopicId = WORKBOOK_TOPIC.NEURON;

export const isWorkbookTopicId = (value: unknown): value is WorkbookTopicId =>
  WORKBOOK_TOPICS.some((topic) => topic.id === value);
