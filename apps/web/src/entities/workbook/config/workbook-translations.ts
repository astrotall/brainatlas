import { LOCALE } from '@/shared/config';
import { NAMESPACE, registerNamespace } from '@/shared/i18n';
import en from './locales/en.json';
import ru from './locales/ru.json';

export type WorkbookTranslations = typeof ru;

export const WORKBOOK_TRANSLATIONS = { [LOCALE.RU]: ru, [LOCALE.EN]: en } as const;

registerNamespace(NAMESPACE.WORKBOOK, WORKBOOK_TRANSLATIONS);
