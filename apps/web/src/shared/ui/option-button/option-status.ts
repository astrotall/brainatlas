export const OPTION_STATUS = {
  IDLE: 'idle',
  CORRECT: 'correct',
  INCORRECT: 'incorrect',
} as const;

export type OptionStatus = (typeof OPTION_STATUS)[keyof typeof OPTION_STATUS];

export const optionStatus = <Option>(
  option: Option,
  selected: Option | null,
  correct: Option,
): OptionStatus => {
  if (selected === null) {
    return OPTION_STATUS.IDLE;
  }
  if (option === correct) {
    return OPTION_STATUS.CORRECT;
  }
  return option === selected ? OPTION_STATUS.INCORRECT : OPTION_STATUS.IDLE;
};
