import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { TopicList } from './topic-list';

const TOPICS = [
  { id: 'neuron', title: 'Neuron' },
  { id: 'synapse', title: 'Synapse' },
];

describe('TopicList', () => {
  it('marks only the selected topic as current', () => {
    render(<TopicList label="Topics" topics={TOPICS} selectedId="synapse" onSelect={vi.fn()} />);

    expect(screen.getByRole('button', { name: 'Synapse' })).toHaveAttribute('aria-current', 'true');
    expect(screen.getByRole('button', { name: 'Neuron' })).not.toHaveAttribute('aria-current');
  });

  it('reports the id of the topic that was picked', async () => {
    const onSelect = vi.fn();
    render(<TopicList label="Topics" topics={TOPICS} selectedId={null} onSelect={onSelect} />);

    await userEvent.click(screen.getByRole('button', { name: 'Neuron' }));

    expect(onSelect).toHaveBeenCalledExactlyOnceWith('neuron');
  });

  it('keeps the visible number out of the accessible name', () => {
    render(<TopicList label="Topics" topics={TOPICS} selectedId={null} onSelect={vi.fn()} />);

    expect(screen.getByRole('navigation', { name: 'Topics' })).toBeInTheDocument();
    expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual([
      '01Neuron',
      '02Synapse',
    ]);
  });

  it('names a topic by its title and caption and shows the count', () => {
    render(
      <TopicList
        label="Topics"
        count="1 / 4"
        topics={[{ id: 'neuron', title: 'Neuron', caption: 'Cells' }]}
        selectedId={null}
        onSelect={vi.fn()}
      />,
    );

    expect(screen.getByRole('button', { name: 'Neuron Cells' })).toBeInTheDocument();
    expect(screen.getByText('1 / 4')).toBeInTheDocument();
  });
});
