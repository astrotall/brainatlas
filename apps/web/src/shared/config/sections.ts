export const SECTION_ID = {
  TOP: 'top',
  COURSE: 'course',
  ATLAS: 'atlas',
  RESOURCES: 'resources',
  REVIEWS: 'reviews',
  TEAM: 'team',
} as const;

export type SectionId = (typeof SECTION_ID)[keyof typeof SECTION_ID];

export const toSectionAnchor = (id: SectionId): string => `#${id}`;
