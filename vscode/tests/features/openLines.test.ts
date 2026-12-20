import { beforeEach, expect, test, vi } from 'vitest';
import { openLines } from '../../src/features/openLines';
import { fakeEditor, window } from '../fakes/vscode';
import { actionEvent as event, featuresOf } from './support';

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

  await featuresOf({ openLines }).set.handle(event({ kind: 'open', file: '/work/a.py', start: 20, end: 24 }));

  expect(window.showTextDocument).toHaveBeenCalledWith(
    expect.objectContaining({ fsPath: '/work/a.py' }),
    { viewColumn: 2, preserveFocus: true },
  );
  expect(opened.revealRange.mock.calls[0]![0]).toMatchObject({ startLine: 19, endLine: 23 });
});

test('open without lines shows the file and does not move in it', async () => {
  const opened = fakeEditor('/work/a.py');
  window.showTextDocument.mockResolvedValueOnce(opened);

  await featuresOf({ openLines }).set.handle(event({ kind: 'open', file: '/work/a.py' }));

  expect(window.showTextDocument).toHaveBeenCalledTimes(1);
  expect(opened.revealRange).not.toHaveBeenCalled();
});
