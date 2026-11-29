import { LOCALE } from '@/shared/config';
import { NAMESPACE, registerNamespace } from '@/shared/i18n';
import en from './locales/en.json';
import ru from './locales/ru.json';

export type HomeTranslations = typeof ru;

export const HOME_TRANSLATIONS = { [LOCALE.RU]: ru, [LOCALE.EN]: en } as const;

registerNamespace(NAMESPACE.HOME, HOME_TRANSLATIONS);
