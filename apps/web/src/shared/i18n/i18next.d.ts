import type { DEFAULT_NAMESPACE, LocaleResources } from './resources';

declare module 'i18next' {
  interface CustomTypeOptions {
    defaultNS: typeof DEFAULT_NAMESPACE;
    resources: LocaleResources;
  }
}
