import { expect, test } from 'vitest';
import { placeOf } from '../../src/place/place';
import { fakeEditor } from '../fakes/vscode';

const window = { id: 'w1', name: 'project', folder: '/work/project' };
const nothing = { name: 'project', folder: '/work/project', file: null, selection: null, visible: null };

test('a file is reported with the selected lines and the lines on screen, counted from 1', () => {
  const editor = fakeEditor('/work/project/a.py', { selection: [11, 4, 14, 2], visible: [9, 49] });

  expect(placeOf(window, editor, false)).toEqual({
    name: 'project',
    folder: '/work/project',
    file: '/work/project/a.py',
    selection: { start: 12, end: 15 },
    visible: { start: 10, end: 50 },
  });
});

test('whole lines selected do not take in the line the selection ends before; a bare cursor selects nothing', () => {
  const wholeLines = fakeEditor('/a.py', { selection: [2, 0, 5, 0] });

  expect(placeOf(window, wholeLines, false).selection).toEqual({ start: 3, end: 5 });
  expect(placeOf(window, fakeEditor('/a.py'), false).selection).toBeNull();
});

test('what is not a file on disk is reported with no file', () => {
  expect(placeOf(window, undefined, false)).toEqual(nothing);
  expect(placeOf(window, fakeEditor('Untitled-1', { scheme: 'untitled' }), false)).toEqual(nothing);
  expect(placeOf(window, fakeEditor('extension-output', { scheme: 'output' }), false)).toEqual(nothing);
  expect(placeOf(window, fakeEditor('/work/project/a.py'), true)).toEqual(nothing);
});
