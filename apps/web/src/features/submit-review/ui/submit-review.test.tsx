import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { API_ERROR_CODE, ApiError } from '@/shared/api';
import { DEFAULT_LOCALE, LOCALE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { REVIEW_TEXT_MIN_LENGTH } from '../config/review-limits';
import type { SubmitReviewHandler } from '../model/review-draft';
import { SubmitReview } from './submit-review';

const VALID_TEXT = 'Отличный курс, всё понятно.';
const VALID_NAME = 'Анна';
const SITE_KEY = '1x00000000000000000000AA';

let issued = 0;
const remove = vi.fn<(widgetId: string) => void>();

const installTurnstile = (): void => {
  window.turnstile = {
    render: (_container, options) => {
      issued += 1;
      options.callback(`token-${issued}`);
      return `widget-${issued}`;
    },
    remove,
  };
};

const renderForm = (onSubmit: SubmitReviewHandler): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <SubmitReview onSubmit={onSubmit} siteKey={SITE_KEY} />
    </I18nextProvider>,
  );
};

const fill = async (stars: number | null, text: string, name = VALID_NAME): Promise<void> => {
  if (name !== '') {
    await userEvent.type(screen.getByLabelText(i18n.t('review:form.name')), name);
  }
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

beforeEach(() => {
  issued = 0;
  installTurnstile();
});

afterEach(async () => {
  cleanup();
  delete window.turnstile;
  remove.mockClear();
  await i18n.changeLanguage(DEFAULT_LOCALE);
});

describe('SubmitReview', () => {
  it('asks for a rating before sending', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>();
    renderForm(onSubmit);

    await fill(null, VALID_TEXT);
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('review:errors.ratingMissing'),
    );
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('names the minimum length when the text is too short and marks the field invalid', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>();
    renderForm(onSubmit);

    await fill(4, 'Коротко');
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(String(REVIEW_TEXT_MIN_LENGTH));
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
      name: VALID_NAME,
      text: VALID_TEXT,
      lang: LOCALE.EN,
      turnstileToken: 'token-1',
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

    expect(await screen.findByLabelText(i18n.t('review:form.text'))).toHaveValue('');
    expect(screen.queryAllByRole('button', { pressed: true })).toHaveLength(0);
  });
});

describe('SubmitReview against the API and Turnstile', () => {
  it('sends a fresh Turnstile token after a refused one', async () => {
    const onSubmit = vi
      .fn<SubmitReviewHandler>()
      .mockRejectedValueOnce(new ApiError(403, API_ERROR_CODE.TURNSTILE_FAILED))
      .mockResolvedValueOnce();
    renderForm(onSubmit);

    await fill(5, VALID_TEXT);
    await send();
    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('review:errors.turnstileFailed'),
    );
    await send();

    expect(onSubmit.mock.calls.map(([draft]) => draft.turnstileToken)).toEqual([
      'token-1',
      'token-2',
    ]);
    expect(remove).toHaveBeenCalledWith('widget-1');
  });

  it('never resends a spent token while the next check is still running', async () => {
    const onSubmit = vi
      .fn<SubmitReviewHandler>()
      .mockRejectedValueOnce(new ApiError(503, API_ERROR_CODE.SERVICE_UNAVAILABLE));
    window.turnstile = {
      render: (_container, options) => {
        issued += 1;
        if (issued === 1) {
          options.callback('token-1');
        }
        return `widget-${issued}`;
      },
      remove,
    };
    renderForm(onSubmit);

    await fill(5, VALID_TEXT);
    await send();
    await screen.findByRole('alert');

    expect(screen.getByRole('button', { name: i18n.t('review:form.submit') })).toBeDisabled();
    expect(onSubmit).toHaveBeenCalledOnce();
  });

  it('names the minutes to wait when the API rate-limits the visitor', async () => {
    renderForm(
      vi
        .fn<SubmitReviewHandler>()
        .mockRejectedValue(new ApiError(429, API_ERROR_CODE.RATE_LIMITED, [], 600)),
    );

    await fill(5, VALID_TEXT);
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('review:errors.rateLimited', { count: 10 }),
    );
  });

  it('explains a link the server refused', async () => {
    renderForm(
      vi
        .fn<SubmitReviewHandler>()
        .mockRejectedValue(
          new ApiError(422, API_ERROR_CODE.VALIDATION_FAILED, [
            { field: 'text', reason: 'links_not_allowed' },
          ]),
        ),
    );

    await fill(5, VALID_TEXT);
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('review:errors.linksNotAllowed'),
    );
  });
});

describe('SubmitReview without a usable Turnstile check', () => {
  it('keeps the button disabled until the Turnstile check yields a token', () => {
    window.turnstile = { render: () => 'widget-silent', remove };
    renderForm(vi.fn<SubmitReviewHandler>());

    expect(screen.getByRole('button', { name: i18n.t('review:form.submit') })).toBeDisabled();
  });

  it('says so when the Turnstile script cannot load', async () => {
    delete window.turnstile;
    const append = vi.spyOn(document.head, 'append').mockImplementation((...nodes) => {
      for (const node of nodes) {
        if (node instanceof HTMLScriptElement) {
          node.dispatchEvent(new Event('error'));
        }
      }
    });
    renderForm(vi.fn<SubmitReviewHandler>());

    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('review:form.turnstileFailed'),
    );
    append.mockRestore();
  });

  it('shows a notice instead of the form when no site key is configured', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <SubmitReview onSubmit={vi.fn<SubmitReviewHandler>()} siteKey={null} />
      </I18nextProvider>,
    );

    expect(screen.getByText(i18n.t('review:form.closed'))).toBeInTheDocument();
    expect(screen.queryByRole('form')).toBeNull();
  });
});

describe('SubmitReview author name', () => {
  it('asks for a name before sending and marks only the name field invalid', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>();
    renderForm(onSubmit);

    await fill(5, VALID_TEXT, '   ');
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(i18n.t('review:errors.nameMissing'));
    const name = screen.getByLabelText(i18n.t('review:form.name'));
    expect(name).toHaveAttribute('aria-invalid', 'true');
    expect(name).toHaveAccessibleDescription(i18n.t('review:errors.nameMissing'));
    expect(screen.getByLabelText(i18n.t('review:form.text'))).toHaveAttribute(
      'aria-invalid',
      'false',
    );
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('sends the name trimmed, with inner whitespace runs collapsed', async () => {
    const onSubmit = vi.fn<SubmitReviewHandler>().mockResolvedValue();
    renderForm(onSubmit);

    await fill(5, VALID_TEXT, '  Анна   Мария ');
    await send();

    expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ name: 'Анна Мария' }));
  });

  it('points a link the server refused in the name at the name field', async () => {
    const refused = new ApiError(422, API_ERROR_CODE.VALIDATION_FAILED, [
      { field: 'name', reason: 'links_not_allowed' },
    ]);
    renderForm(vi.fn<SubmitReviewHandler>().mockRejectedValue(refused));

    await fill(5, VALID_TEXT, 'site.example');
    await send();

    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('review:errors.nameLinksNotAllowed'),
    );
    expect(screen.getByLabelText(i18n.t('review:form.name'))).toHaveAttribute(
      'aria-invalid',
      'true',
    );
  });
});

describe('SubmitReview focus after a mistake', () => {
  it('moves the focus to the rating again when the same mistake is sent twice', async () => {
    renderForm(vi.fn<SubmitReviewHandler>());
    const rating = screen.getByRole('group', { name: i18n.t('review:form.rating') });

    await send();
    await waitFor(() => {
      expect(rating).toHaveFocus();
    });
    expect(rating).toHaveAccessibleDescription(i18n.t('review:errors.ratingMissing'));
    await send();

    await waitFor(() => {
      expect(rating).toHaveFocus();
    });
  });

  it('leaves the focus where the visitor types after correcting a mistake', async () => {
    renderForm(vi.fn<SubmitReviewHandler>());

    await fill(5, '');
    await send();
    const text = screen.getByLabelText(i18n.t('review:form.text'));
    await waitFor(() => {
      expect(text).toHaveFocus();
    });
    const name = screen.getByLabelText(i18n.t('review:form.name'));
    await userEvent.type(name, '!');

    expect(name).toHaveFocus();
    expect(screen.queryByRole('alert')).toBeNull();
  });
});
