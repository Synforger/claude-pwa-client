import { mkdirSync, mkdtempSync, realpathSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { beforeEach, expect, test, vi } from 'vitest';
import { languageQueries } from '../../src/features/languageQueries';
import { Uri, workspace } from '../fakes/vscode';
import { commands, languages } from './languageFake';
import { featuresOf, queryEvent } from './support';

vi.mock('vscode', async (original) => (await import('./languageFake')).withLanguage(await original()));

const AT = (line: number, character = 0) => ({ line, character });
const range = (startLine: number, endLine = startLine) => ({ start: AT(startLine), end: AT(endLine) });
const location = (file: string, startLine: number, endLine = startLine) => ({ uri: Uri.file(file), range: range(startLine, endLine) });

let root: string;
let file: string;

beforeEach(() => {
  vi.clearAllMocks();
  root = realpathSync(mkdtempSync(join(tmpdir(), 'u8-')));
  file = join(root, 'a.py');
  writeFileSync(file, 'def f():\n    return g()\n');
  workspace.workspaceFolders = [{ name: 'project', uri: Uri.file(root) }];
});

/** What the window answers to one query. */
async function answerTo(kind: string, args: Record<string, unknown>) {
  const { set, answers } = featuresOf({ languageQueries });
  await set.handle(queryEvent({ kind, ...args }));
  return answers[0]![1];
}

test.each([
  ['definition', 'vscode.executeDefinitionProvider'],
  ['references', 'vscode.executeReferenceProvider'],
  ['implementation', 'vscode.executeImplementationProvider'],
  ['type-definition', 'vscode.executeTypeDefinitionProvider'],
])('%s asks the editor at the place (counted from 1) and answers the places of what it finds', async (kind, command) => {
  commands.executeCommand.mockResolvedValueOnce([
    location('/work/b.py', 9, 11),
    { targetUri: Uri.file('/work/c.py'), targetRange: range(0, 40), targetSelectionRange: range(3), originSelectionRange: range(1) },
  ]);

  const answer = await answerTo(kind, { file, line: 2, column: 12 });

  expect(commands.executeCommand).toHaveBeenCalledWith(command, expect.objectContaining({ fsPath: file }), { line: 1, character: 11 });
  expect(answer).toEqual({
    result: {
      locations: [
        { file: '/work/b.py', start: 10, end: 12 },
        { file: '/work/c.py', start: 4, end: 4 },
      ],
      dropped: 0,
    },
  });
});

test('without a column the query is asked at the first character of the line that is not a space', async () => {
  commands.executeCommand.mockResolvedValueOnce(undefined);

  const answer = await answerTo('definition', { file, line: 2, column: null });

  expect(commands.executeCommand.mock.calls[0]![2]).toEqual({ line: 1, character: 4 });
  expect(answer).toEqual({ result: { locations: [], dropped: 0 } });
});

test('what is past 500 places, and what is not a file on disk, is counted in dropped', async () => {
  const found = Array.from({ length: 503 }, (_, line) => location('/work/b.py', line));
  found.splice(1, 0, { uri: { scheme: 'untitled', fsPath: 'Untitled-1' }, range: range(0) });
  commands.executeCommand.mockResolvedValueOnce(found);

  const answer = (await answerTo('references', { file, line: 1, column: 1 })) as { result: { locations: unknown[]; dropped: number } };

  expect(answer.result.locations).toHaveLength(500);
  expect(answer.result.dropped).toBe(504 - 500);
});

test('calls takes the first item of the place, and answers who calls it or what it calls', async () => {
  const item = { name: 'f', uri: Uri.file(file), selectionRange: range(0) };
  const from = { name: 'main', uri: Uri.file('/work/m.py'), selectionRange: range(4) };
  const to = { name: 'g', uri: Uri.file('/work/g.py'), selectionRange: range(7, 8) };
  commands.executeCommand
    .mockResolvedValueOnce([item, { ...item, name: 'other' }])
    .mockResolvedValueOnce([{ from, fromRanges: [] }])
    .mockResolvedValueOnce([item])
    .mockResolvedValueOnce([{ to, fromRanges: [] }]);

  const incoming = await answerTo('calls', { file, line: 1, column: 5, direction: 'in' });
  const outgoing = await answerTo('calls', { file, line: 1, column: 5, direction: 'out' });

  expect(commands.executeCommand.mock.calls.map(([command]) => command)).toEqual([
    'vscode.prepareCallHierarchy',
    'vscode.provideIncomingCalls',
    'vscode.prepareCallHierarchy',
    'vscode.provideOutgoingCalls',
  ]);
  expect(commands.executeCommand.mock.calls[1]![1]).toBe(item);
  expect(incoming).toEqual({ result: { calls: [{ name: 'main', file: '/work/m.py', start: 5, end: 5 }], dropped: 0 } });
  expect(outgoing).toEqual({ result: { calls: [{ name: 'g', file: '/work/g.py', start: 8, end: 9 }], dropped: 0 } });
});

test('calls at a place with no item answers none', async () => {
  commands.executeCommand.mockResolvedValueOnce([]);

  expect(await answerTo('calls', { file, line: 1, column: 1, direction: 'in' })).toEqual({ result: { calls: [], dropped: 0 } });
});

test('symbols are answered as a list with the name of their kind and of their parent', async () => {
  commands.executeCommand.mockResolvedValueOnce([
    { name: 'Box', kind: 4, range: range(0, 9), children: [{ name: 'open', kind: 5, range: range(2, 4), children: [] }] },
    { name: 'run', kind: 11, range: range(11, 12) },
  ]);

  const answer = await answerTo('symbols', { file });

  expect(commands.executeCommand).toHaveBeenCalledWith('vscode.executeDocumentSymbolProvider', expect.objectContaining({ fsPath: file }));
  expect(answer).toEqual({
    result: {
      symbols: [
        { name: 'Box', kind: 'Class', start: 1, end: 10, parent: null },
        { name: 'open', kind: 'Method', start: 3, end: 5, parent: 'Box' },
        { name: 'run', kind: 'Function', start: 12, end: 13, parent: null },
      ],
    },
  });
});

test('problems are answered with a word for the severity and the message cut', async () => {
  languages.getDiagnostics.mockReturnValueOnce([
    { range: range(4), severity: 1, message: 'late', source: 'ruff' },
    { range: range(1, 2), severity: 0, message: 'x'.repeat(400) },
  ]);

  const answer = (await answerTo('problems', { file })) as { result: { problems: { message: string }[] } };

  expect(languages.getDiagnostics).toHaveBeenCalledWith(expect.objectContaining({ fsPath: file }));
  expect(answer.result.problems.map(({ message, ...rest }) => ({ ...rest, chars: message.length }))).toEqual([
    { start: 2, end: 3, severity: 'error', source: null, chars: 300 },
    { start: 5, end: 5, severity: 'warning', source: 'ruff', chars: 4 },
  ]);
});

test('a file outside the folders of the window, one that a link leads out of them, and a missing one all fail', async () => {
  const outside = realpathSync(mkdtempSync(join(tmpdir(), 'u8-out-')));
  writeFileSync(join(outside, 'secret.py'), 'x = 1\n');
  mkdirSync(join(root, 'sub'));
  symlinkSync(join(outside, 'secret.py'), join(root, 'sub', 'link.py'));

  for (const target of [join(outside, 'secret.py'), join(root, 'sub', 'link.py')]) {
    expect(await answerTo('problems', { file: target })).toEqual({
      error: 'failed',
      message: `${target} is outside the folders this window has open`,
    });
  }
  expect(await answerTo('symbols', { file: join(root, 'none.py') })).toMatchObject({ error: 'failed' });
  expect(commands.executeCommand).not.toHaveBeenCalled();
  expect(languages.getDiagnostics).not.toHaveBeenCalled();
});

test('a window with no folder open fails every query that names a file', async () => {
  workspace.workspaceFolders = undefined;

  expect(await answerTo('definition', { file, line: 1, column: 1 })).toEqual({
    error: 'failed',
    message: 'this window has no folder open',
  });
});

test('a folder opened by a link still holds the files of the folder it leads to', async () => {
  const link = join(realpathSync(mkdtempSync(join(tmpdir(), 'u8-link-'))), 'project');
  symlinkSync(root, link);
  workspace.workspaceFolders = [{ name: 'project', uri: Uri.file(link) }];
  languages.getDiagnostics.mockReturnValueOnce([]);

  expect(await answerTo('problems', { file })).toEqual({ result: { problems: [] } });
});

test('a line past the end of the file, and a place that is not whole numbers from 1, fail', async () => {
  expect(await answerTo('references', { file, line: 99, column: 1 })).toMatchObject({
    error: 'failed',
    message: expect.stringContaining('args.line: 99 is past the last line'),
  });
  expect(await answerTo('references', { file, line: 0, column: 1 })).toMatchObject({ error: 'failed' });
  expect(await answerTo('calls', { file, line: 1, column: 1, direction: 'sideways' })).toMatchObject({ error: 'failed' });
});
