import { expect, test } from 'vitest';
import { placeOf, previewSource } from '../../src/place/place';
import { fakeEditor } from '../fakes/vscode';

const window = { id: 'w1', name: 'project', folder: '/work/project' };
const nothing = { name: 'project', folder: '/work/project', file: null, selection: null, visible: null, preview: false };

test('a file is reported with the selected lines and the lines on screen, counted from 1', () => {
  const editor = fakeEditor('/work/project/a.py', { selection: [11, 4, 14, 2], visible: [9, 49] });

  expect(placeOf(window, editor, false)).toEqual({
    name: 'project',
    folder: '/work/project',
    file: '/work/project/a.py',
    selection: { start: 12, end: 15 },
    visible: { start: 10, end: 50 },
    preview: false,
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

test('a Markdown preview is reported with the file it shows, no lines and the preview mark', () => {
  const editorOfAnother = fakeEditor('/work/project/other.py', { selection: [1, 0, 2, 0] });

  expect(placeOf(window, editorOfAnother, false, { file: '/work/project/README.md' })).toEqual({
    name: 'project',
    folder: '/work/project',
    file: '/work/project/README.md',
    selection: null,
    visible: null,
    preview: true,
  });
});

test('a preview whose file cannot be told is reported with no file and no preview mark', () => {
  expect(placeOf(window, undefined, false, { file: null })).toEqual(nothing);
});

test('the file of a preview is the one open file named by the last word of its title, in any language', () => {
  const open = ['/work/project/README.md', '/work/project/docs/guide.md', '/work/project/a.py'];

  expect(previewSource('Preview README.md', open)).toBe('/work/project/README.md');
  expect(previewSource('プレビュー guide.md', open)).toBe('/work/project/docs/guide.md');
  expect(previewSource('[プレビュー] guide.md', open)).toBe('/work/project/docs/guide.md');
  expect(previewSource('Preview README.md', ['C:\\work\\README.md'])).toBe('C:\\work\\README.md');
});

test('a preview whose file is not open, or is one of two of the same name, has no file; one file counts once', () => {
  expect(previewSource('Preview missing.md', ['/work/project/README.md'])).toBeNull();
  expect(previewSource('Preview README.md', ['/work/a/README.md', '/work/b/README.md'])).toBeNull();
  expect(previewSource('Preview README.md', ['/work/a/README.md', '/work/a/README.md'])).toBe('/work/a/README.md');
  expect(previewSource('', ['/work/a/README.md'])).toBeNull();
});
