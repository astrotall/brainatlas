const ORDINAL_WIDTH = 2;

export const formatOrdinal = (index: number): string =>
  String(index + 1).padStart(ORDINAL_WIDTH, '0');
