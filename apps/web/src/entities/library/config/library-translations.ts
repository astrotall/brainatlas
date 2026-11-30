import { LOCALE } from '@/shared/config';
import { NAMESPACE, registerNamespace } from '@/shared/i18n';
import en from './locales/en.json';
import ru from './locales/ru.json';

export type LibraryTranslations = typeof ru;

export const LIBRARY_TRANSLATIONS = { [LOCALE.RU]: ru, [LOCALE.EN]: en } as const;

registerNamespace(NAMESPACE.LIBRARY, LIBRARY_TRANSLATIONS);
