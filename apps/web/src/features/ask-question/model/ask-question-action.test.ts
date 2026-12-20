import { describe, expect, it, vi } from 'vitest';
import { ApiError, API_ERROR_CODE } from '@/shared/api';
import { QUESTION_FAILURE } from '../lib/question-failure';
import { QUESTION_ERROR } from '../lib/validate-question';
import { createAskQuestionAction, QUESTION_INTENT } from './ask-question-action';
import { INITIAL_QUESTION_RESULT, QUESTION_STATUS } from './question-draft';
import type { AskQuestionHandler } from './question-draft';

const submit = (
  text: string,
  name: string,
  turnstileToken: string | null = 'token',
  contact = '',
) => ({ kind: QUESTION_INTENT.SUBMIT, input: { text, name, contact, turnstileToken } }) as const;

const TEXT = 'Как справиться с тревогой?';

describe('createAskQuestionAction', () => {
  it('sends the trimmed text, an anonymous blank name, no contact and the token', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>().mockResolvedValue();

    const result = await createAskQuestionAction(onSubmit)(
      INITIAL_QUESTION_RESULT,
      submit(`  ${TEXT}  `, '   '),
    );

    expect(onSubmit).toHaveBeenCalledExactlyOnceWith({
      text: TEXT,
      name: null,
      contact: null,
      turnstileToken: 'token',
    });
    expect(result).toEqual({
      ...INITIAL_QUESTION_RESULT,
      status: QUESTION_STATUS.SENT,
      attempts: 1,
    });
  });

  it('sends a name with its whitespace collapsed', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>().mockResolvedValue();

    await createAskQuestionAction(onSubmit)(INITIAL_QUESTION_RESULT, submit(TEXT, ' Анна  @anna '));

    expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ name: 'Анна @anna' }));
  });

  it('sends a trimmed contact', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>().mockResolvedValue();

    await createAskQuestionAction(onSubmit)(
      INITIAL_QUESTION_RESULT,
      submit(TEXT, '', 'token', '  @anna_k \n'),
    );

    expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ contact: '@anna_k' }));
  });

  it('sends nothing for a short text or before the check, and keeps the attempt count', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>();
    const action = createAskQuestionAction(onSubmit);

    const short = await action(INITIAL_QUESTION_RESULT, submit('коротко', ''));
    const unchecked = await action(INITIAL_QUESTION_RESULT, submit(TEXT, '', null));

    expect(short.error).toBe(QUESTION_ERROR.TEXT_TOO_SHORT);
    expect(unchecked.error).toBe(QUESTION_ERROR.TURNSTILE_PENDING);
    expect(unchecked.attempts).toBe(0);
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('spends an attempt on a failure so the next send needs a new token', async () => {
    const onSubmit = vi
      .fn<AskQuestionHandler>()
      .mockRejectedValue(new ApiError(503, API_ERROR_CODE.SERVICE_UNAVAILABLE));

    const result = await createAskQuestionAction(onSubmit)(
      INITIAL_QUESTION_RESULT,
      submit(TEXT, ''),
    );

    expect(result.status).toBe(QUESTION_STATUS.FAILED);
    expect(result.failure?.kind).toBe(QUESTION_FAILURE.UNAVAILABLE);
    expect(result.attempts).toBe(1);
  });

  it('ignores a second send after delivery and starts over on reset', async () => {
    const onSubmit = vi.fn<AskQuestionHandler>().mockResolvedValue();
    const action = createAskQuestionAction(onSubmit);
    const sent = await action(INITIAL_QUESTION_RESULT, submit(TEXT, ''));

    expect(await action(sent, submit(TEXT, ''))).toBe(sent);
    expect(onSubmit).toHaveBeenCalledOnce();
    expect(await action(sent, { kind: QUESTION_INTENT.RESET })).toEqual({
      ...INITIAL_QUESTION_RESULT,
      attempts: 1,
    });
  });
});
