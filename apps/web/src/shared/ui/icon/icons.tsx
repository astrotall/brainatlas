import type { ReactNode } from 'react';

export const ICON = {
  STAR: 'star',
  CHECK: 'check',
  CROSS: 'cross',
  CHECK_CIRCLE: 'check-circle',
  ARROW_UP: 'arrow-up',
  MENU: 'menu',
  CHEVRON_DOWN: 'chevron-down',
} as const;

export type IconName = (typeof ICON)[keyof typeof ICON];

export const ICON_NAMES: readonly IconName[] = Object.values(ICON);

interface IconShape {
  viewBox: string;
  strokeWidth: string;
  body: ReactNode;
}

const ICON_SHAPES: Readonly<Record<IconName, IconShape>> = {
  [ICON.STAR]: {
    viewBox: '0 0 24 24',
    strokeWidth: '1.8',
    body: <path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z" />,
  },
  [ICON.CHECK]: {
    viewBox: '0 0 24 24',
    strokeWidth: '2.5',
    body: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  },
  [ICON.CROSS]: {
    viewBox: '0 0 24 24',
    strokeWidth: '2.5',
    body: <path d="M6.5 6.5l11 11M17.5 6.5l-11 11" />,
  },
  [ICON.CHECK_CIRCLE]: {
    viewBox: '0 0 40 40',
    strokeWidth: '2',
    body: (
      <>
        <circle cx="20" cy="20" r="18" />
        <path d="M12 20.5l5.5 5.5L28 15" strokeWidth="2.5" />
      </>
    ),
  },
  [ICON.ARROW_UP]: {
    viewBox: '0 0 24 24',
    strokeWidth: '2.2',
    body: <path d="M12 19V5M5.5 11.5L12 5l6.5 6.5" />,
  },
  [ICON.MENU]: {
    viewBox: '0 0 24 24',
    strokeWidth: '2.2',
    body: <path d="M4 7h16M4 12h16M4 17h16" />,
  },
  [ICON.CHEVRON_DOWN]: {
    viewBox: '0 0 24 24',
    strokeWidth: '2.2',
    body: <path d="M6 9.5l6 6 6-6" />,
  },
};

export interface IconProps {
  name: IconName;
  isFilled?: boolean;
  className?: string;
}

export const Icon = ({ name, isFilled = false, className }: IconProps): ReactNode => {
  const { viewBox, strokeWidth, body } = ICON_SHAPES[name];

  return (
    <svg
      viewBox={viewBox}
      aria-hidden="true"
      className={className}
      fill={isFilled ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {body}
    </svg>
  );
};
