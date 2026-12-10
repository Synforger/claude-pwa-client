import { beforeEach, expect, test, vi } from 'vitest';
import { parseIdeAction } from '../../src/actions/ideAction';
import { Marks } from '../../src/actions/marks';
import { performAction } from '../../src/actions/performAction';
import { fakeEditor, window } from '../fakes/vscode';

const event = (fields: object): string => JSON.stringify({ type: 'ide-action', ...fields });

/** The lines (counted from 0) now painted in each colour. */
function painted(editor: ReturnType<typeof fakeEditor>) {
  const latest: Record<string, number[][]> = {};
  for (const [style, ranges] of editor.setDecorations.mock.calls) {
    latest[style.backgroundColor] = ranges.map((range: { startLine: number; endLine: number }) => [
      range.startLine,
      range.endLine,
    ]);
  }
  return Object.values(latest);
}

beforeEach(() => {
  vi.clearAllMocks();
  window.visibleTextEditors = [];
});

test('open shows the file at the lines, in the column it is already in, without taking the focus', async () => {
  const shown = fakeEditor('/work/a.py');
  shown.viewColumn = 2;
  window.visibleTextEditors = [shown];
  const opened = fakeEditor('/work/a.py');
  window.showTextDocument.mockResolvedValueOnce(opened);

  await performAction(parseIdeAction(event({ kind: 'open', file: '/work/a.py', start: 20, end: 24 }))!, new Marks());

  expect(window.showTextDocument).toHaveBeenCalledWith(
    expect.objectContaining({ fsPath: '/work/a.py' }),
    { viewColumn: 2, preserveFocus: true },
  );
  expect(opened.revealRange.mock.calls[0]![0]).toMatchObject({ startLine: 19, endLine: 23 });
});

test('mark colours the lines in info, warn or ok, and again when the file comes back on screen', async () => {
  const marks = new Marks();
  const editor = fakeEditor('/work/a.py');
  window.visibleTextEditors = [editor];

  await performAction(parseIdeAction(event({ kind: 'mark', file: '/work/a.py', start: 3, end: 5 }))!, marks);
  await performAction(
    parseIdeAction(event({ kind: 'mark', file: '/work/a.py', start: 8, end: 8, color: 'warn' }))!,
    marks,
  );
  await performAction(
    parseIdeAction(event({ kind: 'mark', file: '/work/a.py', start: 10, end: 11, color: 'ok' }))!,
    marks,
  );

  const colours = [[[2, 4]], [[7, 7]], [[9, 10]]];
  expect(painted(editor)).toEqual(colours);
  const reopened = fakeEditor('/work/a.py');
  marks.paint([reopened as never]);
  expect(painted(reopened)).toEqual(colours);
});

test('clear takes every colour off that file and leaves other files as they are', async () => {
  const marks = new Marks();
  const cleared = fakeEditor('/work/a.py');
  const other = fakeEditor('/work/b.py');
  window.visibleTextEditors = [cleared, other];
  marks.add('/work/a.py', { start: 1, end: 2 }, 'info');
  marks.add('/work/b.py', { start: 4, end: 4 }, 'info');

  await performAction(parseIdeAction(event({ kind: 'clear', file: '/work/a.py' }))!, marks);

  expect(painted(cleared)).toEqual([[], [], []]);
  expect(painted(other)).toEqual([[[3, 3]], [], []]);
});

test('a ping and events that cannot be carried out ask nothing of the window', () => {
  expect(parseIdeAction('{"type":"ping"}')).toBeNull();
  expect(parseIdeAction('not json')).toBeNull();
  expect(parseIdeAction(event({ kind: 'delete', file: '/work/a.py' }))).toBeNull();
  expect(parseIdeAction(event({ kind: 'mark', file: '/work/a.py' }))).toBeNull();
  expect(parseIdeAction(event({ kind: 'open' }))).toBeNull();
});
