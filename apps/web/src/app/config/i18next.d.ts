import type { LibraryTranslations } from '@/entities/library';
import type { WorkbookTranslations } from '@/entities/workbook';
import type { QuestionTranslations } from '@/features/ask-question';
import type { QuizTranslations } from '@/features/take-quiz';
import type { HomeTranslations } from '@/screens/home';
import type { PrivacyTranslations } from '@/screens/privacy';
import type { CoreResources, DEFAULT_NAMESPACE, NAMESPACE } from '@/shared/i18n';

declare module 'i18next' {
  interface CustomTypeOptions {
    defaultNS: typeof DEFAULT_NAMESPACE;
    resources: CoreResources & {
      [NAMESPACE.WORKBOOK]: WorkbookTranslations;
      [NAMESPACE.QUIZ]: QuizTranslations;
      [NAMESPACE.HOME]: HomeTranslations;
      [NAMESPACE.LIBRARY]: LibraryTranslations;
      [NAMESPACE.PRIVACY]: PrivacyTranslations;
      [NAMESPACE.QUESTION]: QuestionTranslations;
    };
  }
}
