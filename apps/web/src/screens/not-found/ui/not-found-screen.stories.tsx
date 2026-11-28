import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { NotFoundScreen } from './not-found-screen';

const meta = {
  title: 'screens/NotFound',
  component: NotFoundScreen,
} satisfies Meta<typeof NotFoundScreen>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};
