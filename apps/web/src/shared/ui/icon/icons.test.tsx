import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { describe, expect, it } from 'vitest';
import { Icon, ICON, ICON_NAMES } from './icons';

const renderIcon = (node: ReactElement): SVGSVGElement => {
  const { container } = render(node);
  const svg = container.querySelector('svg');
  if (svg === null) {
    throw new Error('no svg rendered');
  }
  return svg;
};

describe('Icon', () => {
  it.each(ICON_NAMES)('draws %s as decoration, hidden from screen readers', (name) => {
    const svg = renderIcon(<Icon name={name} />);

    expect(svg).toHaveAttribute('aria-hidden', 'true');
    expect(svg).toHaveAttribute('viewBox');
    expect(svg.childElementCount).toBeGreaterThan(0);
  });

  it('fills only when asked', () => {
    expect(renderIcon(<Icon name={ICON.STAR} isFilled />)).toHaveAttribute('fill', 'currentColor');
    expect(renderIcon(<Icon name={ICON.STAR} />)).toHaveAttribute('fill', 'none');
  });

  it('passes the size and colour classes through', () => {
    expect(renderIcon(<Icon name={ICON.CHECK} className="h-5 w-5" />)).toHaveClass('h-5', 'w-5');
  });
});
