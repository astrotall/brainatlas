import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { TURNSTILE_TEST_SITE_KEY } from '@/shared/config';
import { API_ERROR_CODE, ApiError } from '@/shared/api';
import { SubmitReview } from './submit-review';

const SEND_DELAY_MS = 800;

const meta = {
  title: 'features/submit-review/SubmitReview',
  component: SubmitReview,
  args: { siteKey: TURNSTILE_TEST_SITE_KEY },
  decorators: [
    (Story) => (
      <div className="max-w-md p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof SubmitReview>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Succeeds: Story = {
  args: {
    onSubmit: () =>
      new Promise((resolve) => {
        setTimeout(resolve, SEND_DELAY_MS);
      }),
  },
};

export const Fails: Story = {
  args: { onSubmit: () => Promise.reject(new Error('Service unavailable')) },
};

export const RateLimited: Story = {
  args: {
    onSubmit: () => Promise.reject(new ApiError(429, API_ERROR_CODE.RATE_LIMITED, [], 1200)),
  },
};

export const Closed: Story = {
  args: { onSubmit: () => Promise.resolve(), siteKey: null },
};
