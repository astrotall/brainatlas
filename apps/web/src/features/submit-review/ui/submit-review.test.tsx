import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_LOCALE, LOCALE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { REVIEW_TEXT_MIN_LENGTH } from '../config/review-limits';
import type { SubmitReviewHandler } from '../model/review-draft';
import { SubmitReview } from './submit-review';

const VALID_TEXT = 'Отличный курс, всё понятно.';

const renderForm = (onSubmit: SubmitReviewHandler): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <SubmitReview onSubmit={onSubmit} />
    </I18nextProvider>,
  );
};

const fill = async (stars: number | null, text: string): Promise<void> => {
  if (stars !== null) {
    await userEvent.click(
      screen.getByRole('button', { name: i18n.t('rating.value', { count: stars }) }),
    );
  }
  if (text !== '') {
    await userEvent.type(screen.getByLabelText(i18n.t('review:form.text')), text);
  }
};

const send = async (): Promise<void> => {
  await userEvent.click(screen.getByRole('button', { name: i18n.t('review:form.submit') }));
};

afterEach(async () => {
  await i18n.changeLanguage(DEFAULT_LOCALE);
});

describe('SubmitReview', () => {
  it('asks for a rating before sending', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>();
    renderForm(onSubmit);

    await fill(null, VALID_TEXT);
    await send();

    expect(screen.getByRole('alert')).toHaveTextContent(i18n.t('review:errors.ratingMissing'));
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('names the minimum length when the text is too short and marks the field invalid', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>();
    renderForm(onSubmit);

    await fill(4, 'Коротко');
    await send();

    expect(screen.getByRole('alert')).toHaveTextContent(String(REVIEW_TEXT_MIN_LENGTH));
    expect(screen.getByLabelText(i18n.t('review:form.text'))).toHaveAttribute(
      'aria-invalid',
      'true',
    );
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('sends the trimmed text with the interface language and thanks the visitor', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>().mockResolvedValue();
    await i18n.changeLanguage(LOCALE.EN);
    renderForm(onSubmit);

    await fill(5, `  ${VALID_TEXT}  `);
    await userEvent.click(screen.getByRole('button', { name: i18n.t('review:form.submit') }));

    expect(onSubmit).toHaveBeenCalledExactlyOnceWith({
      rating: 5,
      text: VALID_TEXT,
      lang: LOCALE.EN,
    });
    expect(await screen.findByText(i18n.t('review:sent.title'))).toBeInTheDocument();
  });

  it('sends once when the button is pressed twice while the request is pending', async () => {
    const pending = Promise.withResolvers<void>();
    const onSubmit = vi.fn<SubmitReviewHandler>().mockReturnValue(pending.promise);
    renderForm(onSubmit);

    await fill(5, VALID_TEXT);
    const button = screen.getByRole('button', { name: i18n.t('review:form.submit') });
    await userEvent.dblClick(button);

    expect(onSubmit).toHaveBeenCalledOnce();
    expect(button).toBeDisabled();
    pending.resolve();
    expect(await screen.findByText(i18n.t('review:sent.title'))).toBeInTheDocument();
  });

  it('keeps the draft and explains when sending fails', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>().mockRejectedValue(new Error('503'));
    renderForm(onSubmit);

    await fill(3, VALID_TEXT);
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(i18n.t('review:errors.failed'));
    expect(screen.getByLabelText(i18n.t('review:form.text'))).toHaveValue(VALID_TEXT);
  });

  it('starts a fresh, empty form after "write another"', async () => {
    renderForm(vi.fn<SubmitReviewHandler>().mockResolvedValue());

    await fill(5, VALID_TEXT);
    await send();
    await userEvent.click(await screen.findByRole('button', { name: i18n.t('review:sent.again') }));

    expect(screen.getByLabelText(i18n.t('review:form.text'))).toHaveValue('');
    expect(screen.queryAllByRole('button', { pressed: true })).toHaveLength(0);
  });
});
