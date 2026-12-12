import { expect, test, vi } from 'vitest';
import type { FeatureFactory } from '../../src/features/feature';
import { actionEvent, featuresOf, queryEvent } from './support';

const ONE_ACTION = (run: () => void): FeatureFactory => () => ({ actions: { probe: run } });
const ONE_QUERY = (answer: () => unknown): FeatureFactory => () => ({ queries: { ask: answer } });

test('a ping, text that is not JSON and an action of a kind no feature takes ask nothing of the window', async () => {
  const run = vi.fn();
  const { set, log, answers } = featuresOf({ probe: ONE_ACTION(run) });

  await set.handle('{"type":"ping"}');
  await set.handle('not json');
  await set.handle(actionEvent({ kind: 'delete', file: '/work/a.py' }));
  await set.handle(actionEvent({ file: '/work/a.py' }));

  expect(run).not.toHaveBeenCalled();
  expect(log).not.toHaveBeenCalled();
  expect(answers).toEqual([]);
});

test('an action goes to the feature that takes its kind, with the fields it carries', async () => {
  const run = vi.fn();
  await featuresOf({ probe: ONE_ACTION(run) }).set.handle(actionEvent({ kind: 'probe', file: '/a', start: 3 }));

  expect(run).toHaveBeenCalledWith({ file: '/a', start: 3 });
});

test('an action that fails is written to the log, kept as the last error and does not reach the stream', async () => {
  const { set, log, onFailure } = featuresOf({
    probe: ONE_ACTION(() => {
      throw new Error('no such file');
    }),
  });

  await expect(set.handle(actionEvent({ kind: 'probe', file: '/a' }))).resolves.toBeUndefined();
  expect(log).toHaveBeenCalledWith('could not probe /a: Error: no such file');
  expect(set.lastError).toEqual({ kind: 'probe', message: 'no such file' });
  expect(onFailure).toHaveBeenCalledTimes(1);
});

test('the hands that ask nothing back run one after the other in the order they came', async () => {
  const order: string[] = [];
  const slow = () => new Promise<void>((resolve) => setTimeout(() => (order.push('slow'), resolve()), 30));
  const { set } = featuresOf({
    probe: () => ({
      actions: { slow, quick: () => void order.push('quick') },
    }),
  });

  await Promise.all([set.handle(actionEvent({ kind: 'slow' })), set.handle(actionEvent({ kind: 'quick' }))]);

  expect(order).toEqual(['slow', 'quick']);
});

test('a query the tab stops waiting for is told to stop and is not answered', async () => {
  let aborted = false;
  const { set, answers } = featuresOf({
    probe: () => ({
      queries: {
        pick: (_args, { signal }) =>
          new Promise((resolve) => signal.addEventListener('abort', () => ((aborted = true), resolve('closed')))),
      },
    }),
  });

  const asked = set.handle(queryEvent({ kind: 'pick' }, 'q9'));
  await set.handle(JSON.stringify({ type: 'ide-query-cancel', id: 'q9' }));
  await asked;

  expect(aborted).toBe(true);
  expect(answers).toEqual([]);
});

test('a query that fails is kept as the last error too', async () => {
  const { set } = featuresOf({
    ask: ONE_QUERY(() => {
      throw new Error('no editor');
    }),
  });

  await set.handle(queryEvent({ kind: 'ask' }));

  expect(set.lastError).toEqual({ kind: 'ask', message: 'no editor' });
});

test('a query is answered with what the feature returns, under the id it came with', async () => {
  const { set, answers } = featuresOf({ ask: ONE_QUERY(() => ({ files: ['/a'] })) });

  await set.handle(queryEvent({ kind: 'ask' }));

  expect(answers).toEqual([['q1', { result: { files: ['/a'] } }]]);
});

test('a query of a kind no feature takes is answered unsupported, and one that throws is answered failed', async () => {
  const { set, answers } = featuresOf({
    ask: ONE_QUERY(() => {
      throw new Error('x'.repeat(500));
    }),
  });

  await set.handle(queryEvent({ kind: 'other' }));
  await set.handle(queryEvent({ kind: 'ask' }));

  expect(answers[0]).toEqual(['q1', { error: 'unsupported', message: 'this extension does not take other' }]);
  expect(answers[1]![1]).toEqual({ error: 'failed', message: 'x'.repeat(200) });
});

test('two features that take the same hand are refused when the window starts', () => {
  expect(() => featuresOf({ first: ONE_ACTION(vi.fn()), second: ONE_ACTION(vi.fn()) })).toThrow(
    'second: the action probe is taken by another feature',
  );
});
