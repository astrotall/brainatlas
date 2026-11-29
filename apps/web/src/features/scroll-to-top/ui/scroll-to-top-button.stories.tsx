import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { ScrollToTopButton } from './scroll-to-top-button';

const meta = {
  title: 'features/scroll-to-top/ScrollToTopButton',
  component: ScrollToTopButton,
  decorators: [
    (Story) => (
      <div className="flex min-h-[300vh] flex-col gap-4 p-12">
        <p className="m-0 text-body text-muted">Scroll down: the button appears past 600px.</p>
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof ScrollToTopButton>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};
