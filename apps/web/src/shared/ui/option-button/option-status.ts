export const OPTION_STATUS = {
  IDLE: 'idle',
  CORRECT: 'correct',
  INCORRECT: 'incorrect',
} as const;

export type OptionStatus = (typeof OPTION_STATUS)[keyof typeof OPTION_STATUS];
