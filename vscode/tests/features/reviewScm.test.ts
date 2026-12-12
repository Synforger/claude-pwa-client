import { beforeEach, expect, test, vi } from 'vitest';
import { reviewScm } from '../../src/features/reviewScm';
import { scm } from '../fakes/vscodeRest';
import { actionEvent, featuresOf } from './support';

vi.mock('vscode', () => import('../fakes/vscodeRest'));

beforeEach(() => {
  vi.clearAllMocks();
});

const groupOf = () => scm.createSourceControl.mock.results[0]!.value.groups[0]!;

test('scm-review makes the Source Control group at the first set and each set replaces the one before', async () => {
  const { set, kept } = featuresOf({ reviewScm });
  expect(scm.createSourceControl).not.toHaveBeenCalled();

  await set.handle(actionEvent({ kind: 'scm-review', files: [{ file: '/work/a.py', note: 'check the loop' }] }));
  await set.handle(actionEvent({ kind: 'scm-review', files: [{ file: '/work/b.py', note: 'rename it' }] }));

  expect(scm.createSourceControl).toHaveBeenCalledOnce();
  expect(scm.createSourceControl.mock.results[0]!.value.inputBox.visible).toBe(false);
  expect(groupOf().hideWhenEmpty).toBe(true);
  expect(groupOf().resourceStates).toMatchObject([
    { resourceUri: { fsPath: '/work/b.py' }, decorations: { tooltip: 'rename it' } },
  ]);
  expect(kept).toHaveLength(1);
});

test('an empty set empties the group, and makes none when there was none', async () => {
  const { set } = featuresOf({ reviewScm });
  await set.handle(actionEvent({ kind: 'scm-review', files: [] }));
  expect(scm.createSourceControl).not.toHaveBeenCalled();

  await set.handle(actionEvent({ kind: 'scm-review', files: [{ file: '/work/a.py', note: 'x' }] }));
  await set.handle(actionEvent({ kind: 'scm-review', files: [] }));

  expect(groupOf().resourceStates).toEqual([]);
});

test('args that are not the shape leave the group as it was', async () => {
  const { set } = featuresOf({ reviewScm });
  await set.handle(actionEvent({ kind: 'scm-review', files: [{ file: '/work/a.py', note: 'x' }] }));

  await set.handle(actionEvent({ kind: 'scm-review', files: [{ file: '/work/b.py' }] }));
  await set.handle(actionEvent({ kind: 'scm-review', files: 'a.py' }));
  await set.handle(actionEvent({ kind: 'scm-review' }));

  expect(groupOf().resourceStates).toHaveLength(1);
});
