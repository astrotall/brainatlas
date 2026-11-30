import { LOCALE } from '@/shared/config';
import { NAMESPACE, registerNamespace } from '@/shared/i18n';
import en from './locales/en.json';
import ru from './locales/ru.json';

export type PrivacyTranslations = typeof ru;

export const PRIVACY_TRANSLATIONS = { [LOCALE.RU]: ru, [LOCALE.EN]: en } as const;

registerNamespace(NAMESPACE.PRIVACY, PRIVACY_TRANSLATIONS);
