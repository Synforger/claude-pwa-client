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

  expect(run).toHaveBeenCalledWith({ type: 'ide-action', kind: 'probe', file: '/a', start: 3 });
});

test('an action that fails is written to the log and does not reach the stream', async () => {
  const { set, log } = featuresOf({
    probe: ONE_ACTION(() => {
      throw new Error('no such file');
    }),
  });

  await expect(set.handle(actionEvent({ kind: 'probe', file: '/a' }))).resolves.toBeUndefined();
  expect(log).toHaveBeenCalledWith('could not probe /a: Error: no such file');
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
