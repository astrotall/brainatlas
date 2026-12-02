import { describe, expect, it } from 'vitest';
import { DEFAULT_WORKBOOK_TOPIC, WORKBOOK_TOPIC } from '../config/workbook-topics';
import { bestScore, parseProgress, serializeProgress, topicNote } from './workbook-progress';

const EMPTY = { notes: {}, best: {}, currentTopic: DEFAULT_WORKBOOK_TOPIC };

describe('parseProgress', () => {
  it('reads what the legacy workbook wrote', () => {
    const raw = '{"notes":{"memory":"Гиппокамп"},"best":{"memory":67},"currentTopic":"memory"}';

    expect(parseProgress(raw)).toEqual({
      notes: { memory: 'Гиппокамп' },
      best: { memory: 67 },
      currentTopic: WORKBOOK_TOPIC.MEMORY,
    });
  });

  it.each([
    ['nothing stored', null],
    ['an empty string', ''],
    ['broken JSON', '{"notes":'],
    ['an array', '[]'],
    ['a number', '42'],
    ['null', 'null'],
    ['a string', '"memory"'],
  ])('falls back to empty progress for %s', (_case, raw) => {
    expect(parseProgress(raw)).toEqual(EMPTY);
  });

  it('drops notes that are not strings and keeps the rest', () => {
    const raw = '{"notes":{"neuron":"ok","synapse":5,"sleep":null,"memory":{"x":1}}}';

    expect(parseProgress(raw).notes).toEqual({ neuron: 'ok' });
  });

  it('keeps notes under topic ids it does not know, so a rewrite never loses them', () => {
    expect(parseProgress('{"notes":{"retired-topic":"keep me"}}').notes).toEqual({
      'retired-topic': 'keep me',
    });
  });

  it.each([
    ['an array', '{"notes":["a"],"best":[1]}'],
    ['a string', '{"notes":"a","best":"1"}'],
  ])('treats notes and best given as %s as empty', (_case, raw) => {
    expect(parseProgress(raw)).toEqual(EMPTY);
  });

  it.each([
    ['"80"', 80],
    ['"abc"', 0],
    ['null', 0],
    ['-5', 0],
    ['250', 100],
    ['1e999', 0],
    ['true', 1],
  ])('turns a best score of %s into %i', (stored, expected) => {
    expect(parseProgress(`{"best":{"neuron":${stored}}}`).best).toEqual({ neuron: expected });
  });

  it.each(['"unknown"', '7', 'null', '"__proto__"', '"constructor"'])(
    'opens the first topic when the saved topic is %s',
    (stored) => {
      expect(parseProgress(`{"currentTopic":${stored}}`).currentTopic).toBe(DEFAULT_WORKBOOK_TOPIC);
    },
  );

  it('drops a "__proto__" key instead of letting it reach the prototype', () => {
    const progress = parseProgress('{"notes":{"__proto__":{"polluted":"x"},"neuron":"n"}}');

    expect(progress.notes).toEqual({ neuron: 'n' });
    expect(Object.getPrototypeOf(progress.notes)).toBe(Object.prototype);
    expect(Object.prototype).not.toHaveProperty('polluted');
  });

  it('survives a round trip through serializeProgress', () => {
    const progress = {
      notes: { sleep: 'REM\nNREM' },
      best: { sleep: 100 },
      currentTopic: WORKBOOK_TOPIC.SLEEP,
    };

    expect(parseProgress(serializeProgress(progress))).toEqual(progress);
  });
});

describe('progress readers', () => {
  it('reads zero and an empty note for a topic with nothing saved', () => {
    expect(bestScore(EMPTY, WORKBOOK_TOPIC.MEMORY)).toBeNull();
    expect(topicNote(EMPTY, WORKBOOK_TOPIC.MEMORY)).toBe('');
  });
});
