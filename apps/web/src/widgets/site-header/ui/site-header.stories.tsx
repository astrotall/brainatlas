import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { NAV_KEY } from '../config/nav-items';
import { SiteHeader } from './site-header';

const meta = {
  title: 'widgets/SiteHeader',
  component: SiteHeader,
} satisfies Meta<typeof SiteHeader>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Home: Story = { args: { isHome: true } };

export const InnerPage: Story = { args: { isHome: false, activeItem: NAV_KEY.ATLAS } };
