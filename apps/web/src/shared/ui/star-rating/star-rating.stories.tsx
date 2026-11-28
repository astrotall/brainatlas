import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { StarRating } from './star-rating';
import { StarRatingInput } from './star-rating-input';

const RatingInput = (): ReactNode => {
  const [value, setValue] = useState(0);
  return (
    <StarRatingInput
      label="Оценка"
      value={value}
      getStarLabel={(star) => `${String(star)} из 5`}
      onChange={setValue}
    />
  );
};

const meta = {
  title: 'shared/ui/StarRating',
  component: StarRating,
  args: { value: 4, label: '4 из 5' },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof StarRating>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Display: Story = {};

export const Input: Story = { render: () => <RatingInput /> };
