import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import { BRAND_COLOR, BRAND_COLORS } from '@/shared/config';
import { TeamMemberCard } from './team-member-card';

const meta = {
  title: 'screens/home/TeamMemberCard',
  component: TeamMemberCard,
  args: { name: '[ Имя Фамилия ]', role: '[ Роль ]', color: BRAND_COLOR.BLUE },
  argTypes: { color: { control: 'inline-radio', options: BRAND_COLORS } },
  decorators: [
    (Story) => (
      <div className="max-w-xs p-12">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof TeamMemberCard>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};

export const WithContacts: Story = {
  args: {
    name: 'Александр Жамкочян',
    role: 'Создатель',
    color: BRAND_COLOR.AMBER,
    links: [
      { href: 'mailto:alexzham13@gmail.com', label: 'alexzham13@gmail.com' },
      {
        href: 'https://www.instagram.com/alexzham13/',
        label: 'Instagram @alexzham13',
        isExternal: true,
      },
    ],
  },
};
