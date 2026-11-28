import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { ReviewCard } from './review-card';

const meta = {
  title: 'entities/review/ReviewCard',
  component: ReviewCard,
  args: {
    review: {
      id: '6f1c8f7e-2f7a-4b4f-9a39-1d1f6f0d8a10',
      rating: 5,
      text: 'Здесь будет текст одобренного отзыва. Длинные отзывы переносятся на несколько строк.',
      lang: 'ru',
      translated: false,
      createdAt: '2026-03-05T12:00:00Z',
    },
  },
  decorators: [
    (Story) => (
      <div className="max-w-xl p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof ReviewCard>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Original: Story = {};

export const Translated: Story = {
  args: {
    review: {
      ...meta.args.review,
      rating: 4,
      translated: true,
      text: 'Здесь будет перевод отзыва, написанного на другом языке.',
    },
  },
};

export const HostileText: Story = {
  args: {
    review: {
      ...meta.args.review,
      text: '<img src=x onerror=alert(1)> **не жирный** [не ссылка](https://example.com)',
    },
  },
};
