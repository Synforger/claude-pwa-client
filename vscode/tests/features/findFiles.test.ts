import { beforeEach, expect, test, vi } from 'vitest';
import { findFiles } from '../../src/features/findFiles';
import { findFiles as findFilesOfEditor, Uri, workspace } from '../fakes/vscodeRest';
import { featuresOf, queryEvent } from './support';

vi.mock('vscode', () => import('../fakes/vscodeRest'));

beforeEach(() => {
  vi.clearAllMocks();
  workspace.workspaceFolders = [{ name: 'project', uri: Uri.file('/work/project') }];
  findFilesOfEditor.mockResolvedValue([]);
});

test('find-files gives the paths of the files the editor finds for the glob, in order, asking it for no more than max', async () => {
  const { set, answers } = featuresOf({ findFiles });
  findFilesOfEditor.mockResolvedValue([Uri.file('/work/project/b.py'), Uri.file('/work/project/a.py')]);

  await set.handle(queryEvent({ kind: 'find-files', glob: 'src/**/*.py', max: 20 }));

  expect(findFilesOfEditor).toHaveBeenCalledWith('src/**/*.py', undefined, 20);
  expect(answers).toEqual([['q1', { result: { files: ['/work/project/a.py', '/work/project/b.py'], dropped: 0 } }]]);
});

test('find-files counts a uri that is not a file on disk instead of giving it', async () => {
  const { set, answers } = featuresOf({ findFiles });
  findFilesOfEditor.mockResolvedValue([Uri.file('/work/project/a.py'), { scheme: 'vscode-remote', fsPath: '/x/b.py' }]);

  await set.handle(queryEvent({ kind: 'find-files', glob: '*.py', max: 5 }));

  expect(answers[0]![1]).toEqual({ result: { files: ['/work/project/a.py'], dropped: 1 } });
});

test.each([
  [{ glob: '/etc/*', max: 5 }],
  [{ glob: '~/*', max: 5 }],
  [{ glob: 'C:\\Users\\*', max: 5 }],
  [{ glob: '../*.py', max: 5 }],
  [{ glob: 'src\\..\\..\\*', max: 5 }],
  [{ glob: '', max: 5 }],
  [{ glob: '*.py', max: 0 }],
  [{ glob: '*.py', max: 201 }],
  [{ glob: '*.py' }],
])('find-files fails and asks the editor nothing for %j', async (args) => {
  const { set, answers } = featuresOf({ findFiles });

  await set.handle(queryEvent({ kind: 'find-files', ...args }));

  expect(answers[0]![1]).toMatchObject({ error: 'failed' });
  expect(findFilesOfEditor).not.toHaveBeenCalled();
});

test('find-files fails in a window with no folder open', async () => {
  const { set, answers } = featuresOf({ findFiles });
  workspace.workspaceFolders = undefined;

  await set.handle(queryEvent({ kind: 'find-files', glob: '*.py', max: 5 }));

  expect(answers[0]![1]).toEqual({ error: 'failed', message: 'this window has no folder open' });
});
