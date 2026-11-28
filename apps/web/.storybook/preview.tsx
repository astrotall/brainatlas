import type { Decorator, Preview } from '@storybook/nextjs-vite';
import { z } from 'zod';
import { DEFAULT_LOCALE, DEFAULT_THEME, LOCALES, THEMES } from '../src/shared/config';
import { StorybookShell } from './storybook-shell';
import './storybook.css';

const themeSchema = z.enum(THEMES).catch(DEFAULT_THEME);
const localeSchema = z.enum(LOCALES).catch(DEFAULT_LOCALE);

const withAppShell: Decorator = (Story, context) => (
  <StorybookShell
    theme={themeSchema.parse(context.globals['theme'])}
    locale={localeSchema.parse(context.globals['locale'])}
  >
    <Story />
  </StorybookShell>
);

const preview: Preview = {
  decorators: [withAppShell],
  globalTypes: {
    theme: {
      description: 'Theme',
      toolbar: { title: 'Theme', icon: 'mirror', items: [...THEMES], dynamicTitle: true },
    },
    locale: {
      description: 'Language',
      toolbar: { title: 'Language', icon: 'globe', items: [...LOCALES], dynamicTitle: true },
    },
  },
  initialGlobals: { theme: DEFAULT_THEME, locale: DEFAULT_LOCALE },
  parameters: {
    layout: 'fullscreen',
  },
};

export default preview;
