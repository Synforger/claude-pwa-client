import { mkdir, mkdtemp, realpath, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { beforeEach, expect, test, vi } from 'vitest';
import { notebookCells } from '../../src/features/notebookCells';
import { fakeNotebook, notebookDocuments, openNotebookDocument, Uri, workspace } from '../fakes/vscodeRest';
import { featuresOf, queryEvent } from './support';

vi.mock('vscode', () => import('../fakes/vscodeRest'));

let folder: string;
let outside: string;

beforeEach(async () => {
  vi.clearAllMocks();
  const root = await realpath(await mkdtemp(join(tmpdir(), 'notebook-')));
  folder = join(root, 'project');
  outside = join(root, 'elsewhere');
  await mkdir(folder);
  await mkdir(outside);
  await writeFile(join(folder, 'n.ipynb'), '');
  await writeFile(join(outside, 'x.ipynb'), '');
  workspace.workspaceFolders = [{ name: 'project', uri: Uri.file(folder) }];
  notebookDocuments.length = 0;
});

test('notebook gives each cell its index, kind, language and text, the text cut at 2000 characters and 200 cells at most', async () => {
  const { set, answers } = featuresOf({ notebookCells });
  const cells: [number, string, string][] = [[1, 'markdown', '# Title'], [2, 'python', 'x'.repeat(2500)]];
  openNotebookDocument.mockResolvedValue(fakeNotebook(join(folder, 'n.ipynb'), [...cells, ...Array.from({ length: 250 }, () => cells[0]!)]));

  await set.handle(queryEvent({ kind: 'notebook', file: join(folder, 'n.ipynb') }));

  const { cells: given } = (answers[0]![1] as { result: { cells: Record<string, unknown>[] } }).result;
  expect(given).toHaveLength(200);
  expect(given[0]).toEqual({ index: 0, kind: 'markup', language: 'markdown', text: '# Title' });
  expect(given[1]).toEqual({ index: 1, kind: 'code', language: 'python', text: 'x'.repeat(2000) });
});

test('notebook reads the document the window already has open instead of opening it again', async () => {
  const { set, answers } = featuresOf({ notebookCells });
  notebookDocuments.push(fakeNotebook(join(folder, 'n.ipynb'), [[2, 'python', 'print(1)']]));

  await set.handle(queryEvent({ kind: 'notebook', file: join(folder, 'n.ipynb') }));

  expect(openNotebookDocument).not.toHaveBeenCalled();
  expect(answers[0]![1]).toMatchObject({ result: { cells: [{ text: 'print(1)' }] } });
});

test('notebook fails, opening nothing, for a file outside the folders of the window, a link out of them, and a window with no folder', async () => {
  const { set, answers } = featuresOf({ notebookCells });
  await symlink(join(outside, 'x.ipynb'), join(folder, 'link.ipynb'));
  const refused = async (file: string) => {
    answers.length = 0;
    await set.handle(queryEvent({ kind: 'notebook', file }));
    return (answers[0]![1] as { error: string }).error;
  };

  expect(await refused(join(outside, 'x.ipynb'))).toBe('failed');
  expect(await refused(join(folder, 'link.ipynb'))).toBe('failed');
  workspace.workspaceFolders = undefined;
  expect(await refused(join(folder, 'n.ipynb'))).toBe('failed');
  expect(openNotebookDocument).not.toHaveBeenCalled();
});
