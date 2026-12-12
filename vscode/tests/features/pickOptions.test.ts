import { beforeEach, expect, test, vi } from 'vitest';
import { pickOptions } from '../../src/features/pickOptions';
import { window } from '../fakes/vscode';
import { featuresOf, queryEvent } from './support';

beforeEach(() => vi.clearAllMocks());

/** The list the feature opened last, and the answer given to the tab once the query ends. */
const list = () => window.createQuickPick.mock.results.at(-1)!.value as ReturnType<typeof import('../fakes/vscode').fakeQuickPick>;

test('the person chooses one option and the tab is answered with it', async () => {
  const { set, answers } = featuresOf({ pickOptions });
  const asking = set.handle(queryEvent({ kind: 'pick', title: 'Which?', options: ['a', 'b'], multi: false }));

  expect(list()).toMatchObject({ title: 'Which?', canSelectMany: false, ignoreFocusOut: true });
  expect(list().items.map((item) => item.label)).toEqual(['a', 'b']);
  expect(list().show).toHaveBeenCalled();
  list().accept('b');
  await asking;

  expect(answers).toEqual([['q1', { result: { picked: ['b'] } }]]);
  expect(list().dispose).toHaveBeenCalled();
});

test('with multi the person may choose several, and none is an empty choice, not a closed list', async () => {
  const { set, answers } = featuresOf({ pickOptions });

  const several = set.handle(queryEvent({ kind: 'pick', title: 't', options: ['a', 'b', 'c'], multi: true }, 'q1'));
  expect(list().canSelectMany).toBe(true);
  list().accept('a', 'c');
  await several;
  const none = set.handle(queryEvent({ kind: 'pick', title: 't', options: ['a'], multi: true }, 'q2'));
  list().accept();
  await none;

  expect(answers).toEqual([
    ['q1', { result: { picked: ['a', 'c'] } }],
    ['q2', { result: { picked: [] } }],
  ]);
});

test('a list the person closes without choosing is answered with picked null', async () => {
  const { set, answers } = featuresOf({ pickOptions });
  const asking = set.handle(queryEvent({ kind: 'pick', title: 't', options: ['a'], multi: false }));

  list().hide();
  await asking;

  expect(answers).toEqual([['q1', { result: { picked: null } }]]);
});

test('a tab that stops waiting closes the list in the editor and is given no answer', async () => {
  const { set, answers } = featuresOf({ pickOptions });
  const asking = set.handle(queryEvent({ kind: 'pick', title: 't', options: ['a'], multi: false }));

  await set.handle(JSON.stringify({ type: 'ide-query-cancel', id: 'q1' }));
  await asking;

  expect(list().hide).toHaveBeenCalled();
  expect(answers).toEqual([]);
});

test('an option that reads as an icon is shown as the words it is, and the answer is the option as the tab wrote it', async () => {
  const { set, answers } = featuresOf({ pickOptions });
  const asking = set.handle(queryEvent({ kind: 'pick', title: 't', options: ['$(trash) delete'], multi: false }));

  expect(list().items[0]!.label).toBe('\\$(trash) delete');
  list().accept('\\$(trash) delete');
  await asking;

  expect(answers).toEqual([['q1', { result: { picked: ['$(trash) delete'] } }]]);
});
