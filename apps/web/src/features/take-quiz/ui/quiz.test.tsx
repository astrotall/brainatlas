import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, describe, expect, it } from 'vitest';
import { ROUTE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { QUIZ_OPTION, QUIZ_QUESTION, QUIZ_QUESTIONS } from '../config/quiz-questions';
import type { QuizOptionId, QuizQuestionId } from '../config/quiz-questions';
import { Quiz } from './quiz';

const t = i18n.getFixedT(i18n.language, 'quiz');

const renderQuiz = (): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <Quiz random={() => 0.5} />
    </I18nextProvider>,
  );
};

const answerAll = async (pick: (id: QuizQuestionId) => QuizOptionId): Promise<void> => {
  for (let round = 1; round <= QUIZ_QUESTIONS.length; round += 1) {
    const heading = screen.getByRole('heading', { level: 2 }).textContent;
    const id = QUIZ_QUESTIONS.find(
      (question) => t(`questions.${question.id}.text`) === heading,
    )?.id;
    if (id === undefined) {
      throw new Error(`Unknown question: ${heading}`);
    }
    await userEvent.click(
      screen.getByRole('button', { name: t(`questions.${id}.options.${pick(id)}`) }),
    );
    await userEvent.click(
      screen.getByRole('button', {
        name: round === QUIZ_QUESTIONS.length ? t('finish') : t('next'),
      }),
    );
  }
};

afterEach(cleanup);

describe('Quiz focus', () => {
  it('stays put on load and follows the question, the result and a new round', async () => {
    renderQuiz();
    expect(document.body).toHaveFocus();

    const [firstOption] = screen.getAllByRole('button');
    if (firstOption === undefined) {
      throw new Error('No options');
    }
    await userEvent.click(firstOption);
    await userEvent.click(screen.getByRole('button', { name: t('next') }));
    expect(screen.getByRole('heading', { level: 2 })).toHaveFocus();
    cleanup();

    renderQuiz();
    await answerAll(() => QUIZ_OPTION.A);
    expect(screen.getByRole('heading', { name: t('result.title') })).toHaveFocus();

    await userEvent.click(screen.getByRole('button', { name: t('result.retry') }));
    expect(screen.getByRole('heading', { level: 2 })).toHaveFocus();
  });
});

describe('Quiz result', () => {
  it('explains only the questions answered wrong, including the last one', async () => {
    renderQuiz();
    await answerAll((id) => (id === QUIZ_QUESTION.MEMORY ? QUIZ_OPTION.A : QUIZ_OPTION.B));

    expect(screen.getAllByRole('listitem')).toHaveLength(QUIZ_QUESTIONS.length - 1);
    expect(screen.queryByText(t('questions.memory.text'))).toBeNull();
    expect(
      screen.getByText(
        t('result.mistakes.selected', {
          answer: t('questions.sleepAndBiologicalRhythms.options.b'),
        }),
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        t('result.mistakes.correct', {
          answer: t('questions.sleepAndBiologicalRhythms.options.a'),
        }),
      ),
    ).toBeInTheDocument();
  });

  it('shows no review after a perfect round and still leads to the workbook', async () => {
    renderQuiz();
    await answerAll(() => QUIZ_OPTION.A);

    expect(screen.queryByText(t('result.mistakes.title'))).toBeNull();
    expect(screen.getByRole('link', { name: t('result.openBook') })).toHaveAttribute(
      'href',
      ROUTE.WORKBOOK,
    );
  });

  it('forgets the mistakes when a new round ends', async () => {
    renderQuiz();
    await answerAll(() => QUIZ_OPTION.B);
    await userEvent.click(screen.getByRole('button', { name: t('result.retry') }));
    await answerAll(() => QUIZ_OPTION.A);

    expect(screen.queryByText(t('result.mistakes.title'))).toBeNull();
  });
});
