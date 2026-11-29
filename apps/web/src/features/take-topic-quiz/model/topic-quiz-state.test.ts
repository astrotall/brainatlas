import { describe, expect, it } from 'vitest';
import { TOPIC_OPTION, TOPIC_OPTIONS, TOPIC_QUESTION, TOPIC_QUESTIONS } from '@/entities/workbook';
import { answerQuestion, createTopicRound, summarizeRound } from './topic-quiz-state';

const KEEP_ORDER = (): number => 0.999;

describe('topic quiz state', () => {
  it('starts with every question and option, nothing answered', () => {
    const round = createTopicRound(Math.random);

    expect(round.questions.map((question) => question.id).toSorted()).toEqual(
      [...TOPIC_QUESTIONS].toSorted(),
    );
    round.questions.forEach((question) => {
      expect(question.options.toSorted()).toEqual([...TOPIC_OPTIONS].toSorted());
    });
    expect(round.answers).toEqual({});
    expect(round.isChecked).toBe(false);
  });

  it('lets an answer change until the round is checked', () => {
    const round = createTopicRound(KEEP_ORDER);
    const first = answerQuestion(round, TOPIC_QUESTION.FIRST, TOPIC_OPTION.B);
    const changed = answerQuestion(first, TOPIC_QUESTION.FIRST, TOPIC_OPTION.A);
    const checked = { ...changed, isChecked: true };

    expect(changed.answers).toEqual({ q1: TOPIC_OPTION.A });
    expect(answerQuestion(checked, TOPIC_QUESTION.FIRST, TOPIC_OPTION.C)).toBe(checked);
  });

  it('scores a full correct round as 100%', () => {
    const round = TOPIC_QUESTIONS.reduce(
      (state, id) => answerQuestion(state, id, TOPIC_OPTION.A),
      createTopicRound(KEEP_ORDER),
    );

    expect(summarizeRound(round)).toEqual({ score: 3, total: 3, unanswered: 0, percent: 100 });
  });

  it('counts unanswered questions as wrong and rounds the percentage', () => {
    const round = answerQuestion(
      createTopicRound(KEEP_ORDER),
      TOPIC_QUESTION.SECOND,
      TOPIC_OPTION.A,
    );

    expect(summarizeRound(round)).toEqual({ score: 1, total: 3, unanswered: 2, percent: 33 });
  });

  it('scores two of three as 67%', () => {
    const round = [TOPIC_QUESTION.FIRST, TOPIC_QUESTION.THIRD].reduce(
      (state, id) => answerQuestion(state, id, TOPIC_OPTION.A),
      answerQuestion(createTopicRound(KEEP_ORDER), TOPIC_QUESTION.SECOND, TOPIC_OPTION.C),
    );

    expect(summarizeRound(round).percent).toBe(67);
  });

  it('reports 0% for a round without questions', () => {
    expect(summarizeRound({ questions: [], answers: {}, isChecked: true })).toEqual({
      score: 0,
      total: 0,
      unanswered: 0,
      percent: 0,
    });
  });
});
