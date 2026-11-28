import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { TEXT_LINK_UNDERLINE, TextLink } from './text-link';

const meta = {
  title: 'shared/ui/TextLink',
  component: TextLink,
  args: { href: '#atlas', children: 'Открыть полный атлас' },
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof TextLink>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Internal: Story = {};

export const External: Story = {
  args: { href: 'https://www.brainfacts.org/', isExternal: true, children: 'BrainFacts.org' },
};

export const AlwaysUnderlined: Story = {
  args: {
    href: '/LICENSE-freesurfer.txt',
    underline: TEXT_LINK_UNDERLINE.ALWAYS,
    children: 'LICENSE-freesurfer.txt',
  },
};
