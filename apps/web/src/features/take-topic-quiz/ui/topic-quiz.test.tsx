import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { beforeEach, describe, expect, it } from 'vitest';
import {
  TOPIC_OPTION,
  TOPIC_QUESTION,
  useWorkbookStore,
  WORKBOOK_TOPIC,
} from '@/entities/workbook';
import type { TopicOptionId, TopicQuestionId } from '@/entities/workbook';
import { DEFAULT_LOCALE, STORAGE_KEY } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { TopicQuiz } from './topic-quiz';

const KEEP_ORDER = (): number => 0.999;
const t = i18n.getFixedT(DEFAULT_LOCALE, 'workbook');

const option = (question: TopicQuestionId, id: TopicOptionId): string =>
  t(`topics.neuron.questions.${question}.options.${id}`);

const explanation = (question: TopicQuestionId): string =>
  t(`topics.neuron.questions.${question}.explanation`);

const renderQuiz = (): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <TopicQuiz topicId={WORKBOOK_TOPIC.NEURON} random={KEEP_ORDER} />
    </I18nextProvider>,
  );
};

const check = async (): Promise<void> => {
  await userEvent.click(screen.getByRole('button', { name: t('topicQuiz.check') }));
};

describe('TopicQuiz', () => {
  beforeEach(() => {
    useWorkbookStore.getState().hydrate();
  });

  it('scores the round, explains every answer and saves the best score', async () => {
    renderQuiz();

    await userEvent.click(
      screen.getByRole('radio', { name: option(TOPIC_QUESTION.FIRST, TOPIC_OPTION.A) }),
    );
    await userEvent.click(
      screen.getByRole('radio', { name: option(TOPIC_QUESTION.SECOND, TOPIC_OPTION.B) }),
    );
    await check();

    expect(
      screen.getByText(
        `${t('topicQuiz.scoreUnanswered', { score: 1, total: 3, unanswered: 1 })} ${t('topicQuiz.saved')}`,
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(t('topicQuiz.correct', { explanation: explanation(TOPIC_QUESTION.FIRST) })),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        t('topicQuiz.incorrect', {
          answer: option(TOPIC_QUESTION.THIRD, TOPIC_OPTION.A),
          explanation: explanation(TOPIC_QUESTION.THIRD),
        }),
      ),
    ).toBeInTheDocument();
    screen.getAllByRole('radio').forEach((radio) => {
      expect(radio).toBeDisabled();
    });
    expect(screen.getByRole('button', { name: t('topicQuiz.check') })).toBeDisabled();
    expect(JSON.parse(window.localStorage.getItem(STORAGE_KEY.WORKBOOK) ?? '')).toMatchObject({
      best: { neuron: 33 },
    });
  });

  it('shows the percentage when every question is answered', async () => {
    renderQuiz();

    for (const question of [TOPIC_QUESTION.FIRST, TOPIC_QUESTION.SECOND, TOPIC_QUESTION.THIRD]) {
      await userEvent.click(screen.getByRole('radio', { name: option(question, TOPIC_OPTION.A) }));
    }
    await check();

    expect(
      screen.getByText(
        `${t('topicQuiz.score', { score: 3, total: 3, percent: 100 })} ${t('topicQuiz.saved')}`,
      ),
    ).toBeInTheDocument();
  });

  it('starts a fresh round on retry', async () => {
    renderQuiz();
    await userEvent.click(
      screen.getByRole('radio', { name: option(TOPIC_QUESTION.FIRST, TOPIC_OPTION.A) }),
    );
    await check();

    await userEvent.click(screen.getByRole('button', { name: t('topicQuiz.retry') }));

    expect(screen.getByRole('button', { name: t('topicQuiz.check') })).toBeEnabled();
    screen.getAllByRole('radio').forEach((radio) => {
      expect(radio).toBeEnabled();
      expect(radio).not.toBeChecked();
    });
  });
});
