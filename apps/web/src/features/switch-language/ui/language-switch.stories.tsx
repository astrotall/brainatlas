import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { LanguageSwitch } from './language-switch';

const meta = {
  title: 'features/switch-language/LanguageSwitch',
  component: LanguageSwitch,
  decorators: [
    (Story) => (
      <div className="p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof LanguageSwitch>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};
