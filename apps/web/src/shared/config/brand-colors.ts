export const BRAND_COLOR = {
  RED: 'red',
  AMBER: 'amber',
  GREEN: 'green',
  BLUE: 'blue',
  VIOLET: 'violet',
  TERRACOTTA: 'terracotta',
  INDIGO: 'indigo',
} as const;

export type BrandColor = (typeof BRAND_COLOR)[keyof typeof BRAND_COLOR];

export const BRAND_COLORS: readonly BrandColor[] = Object.values(BRAND_COLOR);
