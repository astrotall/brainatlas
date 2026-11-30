import type { ReactNode } from 'react';

export interface ThemeIconProps {
  isDark: boolean;
}

const SUN_RAYS = [0, 45, 90, 135, 180, 225, 270, 315];

export const ThemeIcon = ({ isDark }: ThemeIconProps): ReactNode =>
  isDark ? (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="h-5.5 w-5.5">
      {SUN_RAYS.map((angle) => (
        <rect
          key={angle}
          x="11"
          y="1.5"
          width="2"
          height="4"
          rx="1"
          transform={`rotate(${String(angle)} 12 12)`}
          className="fill-sun-ray"
        />
      ))}
      <circle cx="12" cy="12" r="5" className="fill-sun" />
    </svg>
  ) : (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="h-5.5 w-5.5">
      <path d="M15.5 3.2A9 9 0 1 0 20.8 15 7.2 7.2 0 0 1 15.5 3.2Z" className="fill-moon" />
      <path
        d="M18.5 3.5l.55 1.45L20.5 5.5l-1.45.55L18.5 7.5l-.55-1.45L16.5 5.5l1.45-.55Z"
        className="fill-moon-star"
      />
    </svg>
  );
