import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { API_ERROR_CODE, ApiError } from '@/shared/api';
import { DEFAULT_LOCALE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import type { AskQuestionHandler } from '../model/question-draft';
import { AskQuestion } from './ask-question';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'question');
const TEXT = 'Как справиться с тревогой перед экзаменом?';
let issued = 0;

const renderForm = (onSubmit: AskQuestionHandler, siteKey: string | null = 'key'): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <AskQuestion onSubmit={onSubmit} siteKey={siteKey} />
    </I18nextProvider>,
  );
};

const type = async (text: string, name = ''): Promise<void> => {
  await userEvent.type(screen.getByLabelText(t('form.text')), text);
  if (name !== '') {
    await userEvent.type(screen.getByLabelText(t('form.name')), name);
  }
};

const send = async (): Promise<void> => {
  await userEvent.click(screen.getByRole('button', { name: t('form.submit') }));
};

beforeEach(() => {
  issued = 0;
  window.turnstile = {
    render: (_container, options) => {
      issued += 1;
      options.callback(`token-${issued}`);
      return `widget-${issued}`;
    },
    remove: vi.fn(),
  };
});

afterEach(() => {
  cleanup();
  delete window.turnstile;
});

describe('AskQuestion', () => {
  it('sends an anonymous question and thanks the visitor', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>().mockResolvedValue();
    renderForm(onSubmit);

    await type(TEXT);
    await send();

    expect(onSubmit).toHaveBeenCalledExactlyOnceWith({
      text: TEXT,
      name: null,
      contact: null,
      turnstileToken: 'token-1',
    });
    expect(await screen.findByText(t('sent.title'))).toBeInTheDocument();
  });

  it('describes the optional name with its hint and sends a Telegram handle', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>().mockResolvedValue();
    renderForm(onSubmit);

    expect(screen.getByLabelText(t('form.name'))).toHaveAccessibleDescription(t('form.nameHint'));
    await type(TEXT, '@anna_k');
    await send();

    expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ name: '@anna_k' }));
  });

  it('puts a too short question back with the error under it and the focus in it', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>();
    renderForm(onSubmit);

    await type('Коротко');
    await send();

    const text = screen.getByLabelText(t('form.text'));
    expect(await screen.findByRole('alert')).toHaveTextContent('10');
    await waitFor(() => {
      expect(text).toHaveFocus();
    });
    expect(text).toHaveAttribute('aria-invalid', 'true');
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('keeps the text and asks for a new check after the cap, with a fresh token', async () => {
    const onSubmit = vi
      .fn<AskQuestionHandler>()
      .mockRejectedValueOnce(new ApiError(429, API_ERROR_CODE.UNKNOWN))
      .mockResolvedValueOnce();
    renderForm(onSubmit);

    await type(TEXT);
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(t('errors.rateLimitedLater'));
    expect(screen.getByLabelText(t('form.text'))).toHaveValue(TEXT);
    await send();
    expect(onSubmit.mock.calls.map(([draft]) => draft.turnstileToken)).toEqual([
      'token-1',
      'token-2',
    ]);
  });

  it('points a refused email in the name at the name field', async () => {
    renderForm(
      vi
        .fn<AskQuestionHandler>()
        .mockRejectedValue(
          new ApiError(422, API_ERROR_CODE.VALIDATION_FAILED, [
            { field: 'name', reason: 'links_not_allowed' },
          ]),
        ),
    );

    await type(TEXT, 'anna@mail.ru');
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(t('errors.nameLinksNotAllowed'));
    expect(screen.getByLabelText(t('form.name'))).toHaveAttribute('aria-invalid', 'true');
  });

  it('says questions are closed when no site key is configured', () => {
    renderForm(vi.fn<AskQuestionHandler>(), null);

    expect(screen.getByText(t('form.closed'))).toBeInTheDocument();
    expect(screen.queryByRole('form')).toBeNull();
  });
});

describe('AskQuestion contact', () => {
  it('describes the optional contact with its hint and sends an email', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>().mockResolvedValue();
    renderForm(onSubmit);

    const contact = screen.getByLabelText(t('form.contact'));
    expect(contact).toHaveAccessibleDescription(t('form.contactHint'));
    await type(TEXT);
    await userEvent.type(contact, ' anna@mail.ru ');
    await send();

    expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ contact: 'anna@mail.ru' }));
  });

  it('keeps a phone number back with the error under the contact and the focus in it', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>();
    renderForm(onSubmit);

    await type(TEXT);
    const contact = screen.getByLabelText(t('form.contact'));
    await userEvent.type(contact, '+79991234567');
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(t('errors.contactInvalid'));
    await waitFor(() => {
      expect(contact).toHaveFocus();
    });
    expect(contact).toHaveAttribute('aria-invalid', 'true');
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('points a contact the API refuses at the contact field and keeps it', async () => {
    renderForm(
      vi
        .fn<AskQuestionHandler>()
        .mockRejectedValue(
          new ApiError(422, API_ERROR_CODE.VALIDATION_FAILED, [
            { field: 'contact', reason: 'links_not_allowed' },
          ]),
        ),
    );

    await type(TEXT);
    const contact = screen.getByLabelText(t('form.contact'));
    await userEvent.type(contact, '@anna_k');
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(t('errors.contactInvalid'));
    expect(contact).toHaveAttribute('aria-invalid', 'true');
    expect(contact).toHaveValue('@anna_k');
  });
});
