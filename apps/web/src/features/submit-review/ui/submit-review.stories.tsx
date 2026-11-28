import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { SubmitReview } from './submit-review';

const SEND_DELAY_MS = 800;

const meta = {
  title: 'features/submit-review/SubmitReview',
  component: SubmitReview,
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
