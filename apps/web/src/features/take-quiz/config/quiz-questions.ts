export const QUIZ_OPTION = {
  A: 'a',
  B: 'b',
  C: 'c',
} as const;

export type QuizOptionId = (typeof QUIZ_OPTION)[keyof typeof QUIZ_OPTION];

export const QUIZ_QUESTION = {
  NEURONS: 'neurons',
  ELECTRICAL_SIGNALS: 'electricalSignals',
  SYNAPSES: 'synapses',
  BRAIN_SYSTEMS: 'brainSystems',
  MEMORY: 'memory',
  NEUROPLASTICITY: 'neuroplasticity',
  RESEARCH_METHODS: 'researchMethods',
  SLEEP: 'sleepAndBiologicalRhythms',
} as const;

export type QuizQuestionId = (typeof QUIZ_QUESTION)[keyof typeof QUIZ_QUESTION];

export interface QuizQuestion {
  id: QuizQuestionId;
  options: readonly QuizOptionId[];
  correct: QuizOptionId;
}

const ALL_OPTIONS: readonly QuizOptionId[] = Object.values(QUIZ_OPTION);

export const QUIZ_QUESTIONS: readonly QuizQuestion[] = Object.values(QUIZ_QUESTION).map((id) => ({
  id,
  options: ALL_OPTIONS,
  correct: QUIZ_OPTION.A,
}));
