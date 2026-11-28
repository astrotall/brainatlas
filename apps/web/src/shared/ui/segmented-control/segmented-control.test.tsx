import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { SegmentedControl } from './segmented-control';
import type { SegmentedOption } from './segmented-control';

const OPTIONS: readonly SegmentedOption<'ru' | 'en'>[] = [
  { value: 'ru', label: 'RU', ariaLabel: 'Russian' },
  { value: 'en', label: 'EN', ariaLabel: 'English' },
];

describe('SegmentedControl', () => {
  it('names the group and presses only the selected option', () => {
    render(<SegmentedControl label="Language" options={OPTIONS} value="en" onChange={vi.fn()} />);

    expect(screen.getByRole('group', { name: 'Language' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'English' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Russian' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
  });

  it('reports the value of the option that was clicked', async () => {
    const onChange = vi.fn();
    render(<SegmentedControl label="Language" options={OPTIONS} value="ru" onChange={onChange} />);

    await userEvent.click(screen.getByRole('button', { name: 'English' }));

    expect(onChange).toHaveBeenCalledExactlyOnceWith('en');
  });

  it('falls back to the visible label when an option has no aria label', () => {
    render(
      <SegmentedControl
        label="Mode"
        options={[{ value: 'a', label: 'Alpha' }]}
        value="a"
        onChange={vi.fn()}
      />,
    );

    expect(screen.getByRole('button', { name: 'Alpha' })).toBeInTheDocument();
  });
});
