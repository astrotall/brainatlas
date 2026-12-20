'use client';

import '../config/question-translations';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { useLocale } from '@/shared/i18n';
import { Panel, TurnstileWidget } from '@/shared/ui';
import { QUESTION_STATUS } from '../model/question-draft';
import type { AskQuestionHandler } from '../model/question-draft';
import { useQuestionForm } from '../model/use-question-form';
import { questionErrorField, questionErrorMessage } from './error-message';
import { QuestionForm } from './question-form';
import { QuestionSent } from './question-sent';

export interface AskQuestionProps {
  onSubmit: AskQuestionHandler;
  siteKey: string | null;
}

export const AskQuestion = ({ onSubmit, siteKey }: AskQuestionProps): ReactNode => {
  const { t } = useTranslation('question');
  const locale = useLocale();
  const form = useQuestionForm(onSubmit);

  if (siteKey === null) {
    return (
      <Panel>
        <p className="m-0 text-body text-muted">{t('form.closed')}</p>
      </Panel>
    );
  }

  if (form.status === QUESTION_STATUS.SENT) {
    return (
      <QuestionSent
        title={t('sent.title')}
        text={t('sent.text')}
        againLabel={t('sent.again')}
        onAgain={form.reset}
      />
    );
  }

  return (
    <QuestionForm
      labels={{
        form: t('form.label'),
        text: t('form.text'),
        placeholder: t('form.placeholder'),
        name: t('form.name'),
        namePlaceholder: t('form.namePlaceholder'),
        nameHint: t('form.nameHint'),
        contact: t('form.contact'),
        contactPlaceholder: t('form.contactPlaceholder'),
        contactHint: t('form.contactHint'),
        submit: form.isPending ? t('form.submitting') : t('form.submit'),
      }}
      text={form.text}
      name={form.name}
      contact={form.contact}
      errorMessage={questionErrorMessage(t, form.error, form.failure)}
      errorField={questionErrorField(form.error, form.failure)}
      isSubmitting={form.isPending}
      isSubmitBlocked={!form.hasToken}
      turnstile={
        <TurnstileWidget
          key={form.turnstileRound}
          siteKey={siteKey}
          language={locale}
          failedLabel={t('form.turnstileFailed')}
          onToken={form.changeToken}
        />
      }
      onTextChange={form.changeText}
      onNameChange={form.changeName}
      onContactChange={form.changeContact}
      onSubmit={form.submit}
    />
  );
};
