import { beforeEach, expect, test, vi } from 'vitest';
import { markLines } from '../../src/features/markLines';
import { events, fakeEditor, window } from '../fakes/vscode';
import { actionEvent as event, featuresOf } from './support';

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

test('mark colours the lines in info, warn or ok, and again when the file comes back on screen', async () => {
  const { set } = featuresOf({ markLines });
  const editor = fakeEditor('/work/a.py');
  window.visibleTextEditors = [editor];

  await set.handle(event({ kind: 'mark', file: '/work/a.py', start: 3, end: 5 }));
  await set.handle(event({ kind: 'mark', file: '/work/a.py', start: 8, end: 8, color: 'warn' }));
  await set.handle(event({ kind: 'mark', file: '/work/a.py', start: 10, end: 11, color: 'ok' }));

  const colours = [[[2, 4]], [[7, 7]], [[9, 10]]];
  expect(painted(editor)).toEqual(colours);
  const reopened = fakeEditor('/work/a.py');
  events.visibleEditors.fire([reopened]);
  expect(painted(reopened)).toEqual(colours);
});

test('clear takes every colour off that file and leaves other files as they are', async () => {
  const { set } = featuresOf({ markLines });
  const cleared = fakeEditor('/work/a.py');
  const other = fakeEditor('/work/b.py');
  window.visibleTextEditors = [cleared, other];
  await set.handle(event({ kind: 'mark', file: '/work/a.py', start: 1, end: 2 }));
  await set.handle(event({ kind: 'mark', file: '/work/b.py', start: 4, end: 4 }));

  await set.handle(event({ kind: 'clear', file: '/work/a.py' }));

  expect(painted(cleared)).toEqual([[], [], []]);
  expect(painted(other)).toEqual([[[3, 3]], [], []]);
});

test('a mark with no lines and a hand with no file ask nothing of the editor', async () => {
  const { set } = featuresOf({ markLines });
  const editor = fakeEditor('/work/a.py');
  window.visibleTextEditors = [editor];

  await set.handle(event({ kind: 'mark', file: '/work/a.py' }));
  await set.handle(event({ kind: 'clear' }));

  expect(editor.setDecorations).not.toHaveBeenCalled();
});
