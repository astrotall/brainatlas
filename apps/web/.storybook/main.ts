import tailwindcss from '@tailwindcss/postcss';
import type { StorybookConfig } from '@storybook/nextjs-vite';

const config: StorybookConfig = {
  framework: { name: '@storybook/nextjs-vite', options: {} },
  stories: ['./showcase/*.stories.tsx', '../src/**/*.stories.tsx'],
  addons: ['@storybook/addon-a11y'],
  staticDirs: [],
  core: { disableTelemetry: true },
  viteFinal: (viteConfig) => ({
    ...viteConfig,
    publicDir: false,
    css: { ...viteConfig.css, postcss: { plugins: [tailwindcss()] } },
  }),
};

export default config;
