import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { OptionButton } from './option-button';
import { OPTION_STATUS } from './option-status';

describe('OptionButton', () => {
  it('selects the option on click while it is open', async () => {
    const onSelect = vi.fn();
    render(<OptionButton label="Myelin" onSelect={onSelect} />);

    await userEvent.click(screen.getByRole('button', { name: 'Myelin' }));

    expect(onSelect).toHaveBeenCalledOnce();
  });

  it('ignores clicks once the question is answered', async () => {
    const onSelect = vi.fn();
    render(
      <OptionButton
        label="Myelin"
        status={OPTION_STATUS.CORRECT}
        statusLabel="Correct"
        isDisabled
        onSelect={onSelect}
      />,
    );

    await userEvent.click(screen.getByRole('button'));

    expect(onSelect).not.toHaveBeenCalled();
  });

  it.each([
    [OPTION_STATUS.CORRECT, 'Correct'],
    [OPTION_STATUS.INCORRECT, 'Not quite'],
  ] as const)('tells %s apart in text, not only by colour', (status, statusLabel) => {
    render(
      <OptionButton label="Myelin" status={status} statusLabel={statusLabel} onSelect={vi.fn()} />,
    );

    expect(screen.getByRole('button')).toHaveAccessibleName(`Myelin ${statusLabel}`);
  });
});
