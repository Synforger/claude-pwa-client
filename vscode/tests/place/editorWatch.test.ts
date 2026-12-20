import { afterEach, expect, test } from 'vitest';
import { readPlace } from '../../src/place/editorWatch';
import { TabInputText, TabInputTextDiff, TabInputWebview, Uri, fakeEditor, window, workspace } from '../fakes/vscode';

const identity = { id: 'w1', name: 'project', folder: '/work/project' };
const PREVIEW_TYPE = 'mainThreadWebview-markdown.preview';

const textTab = (path: string) => ({ input: new TabInputText(Uri.file(path)), label: path.split('/').pop() });
const previewTab = (label: string) => ({ input: new TabInputWebview(PREVIEW_TYPE), label });

function show(front: { input: unknown; label?: string } | undefined, others: { input: unknown; label?: string }[] = []) {
  window.tabGroups.activeTabGroup.activeTab = front;
  window.tabGroups.all = [{ tabs: front ? [front, ...others] : others }];
}

afterEach(() => {
  window.activeTextEditor = undefined;
  show(undefined);
  workspace.textDocuments = [];
});

test('a file in front is reported with its lines and no preview mark', () => {
  window.activeTextEditor = fakeEditor('/work/project/a.py');
  show(textTab('/work/project/a.py'));

  expect(readPlace(identity)).toMatchObject({ file: '/work/project/a.py', visible: { start: 1, end: 40 }, preview: false });
});

test('a Markdown preview in front gives the open file of its title, found in a tab', () => {
  show(previewTab('Preview README.md'), [textTab('/work/project/README.md'), textTab('/work/project/a.py')]);

  expect(readPlace(identity)).toEqual({
    name: 'project',
    folder: '/work/project',
    file: '/work/project/README.md',
    selection: null,
    visible: null,
    preview: true,
  });
});

test('a Markdown preview in front gives the file of its title found among the loaded documents, in any language', () => {
  show(previewTab('プレビュー notes.md'));
  workspace.textDocuments = [{ uri: Uri.file('/work/project/notes.md') }, { uri: Uri.file('/work/project/b.py') }];

  expect(readPlace(identity)).toMatchObject({ file: '/work/project/notes.md', preview: true });
});

test('the same file open in a tab and as a document counts once', () => {
  show(previewTab('Preview README.md'), [textTab('/work/project/README.md')]);
  workspace.textDocuments = [{ uri: Uri.file('/work/project/README.md') }];

  expect(readPlace(identity)).toMatchObject({ file: '/work/project/README.md', preview: true });
});

test('a preview of two files of one name, or of a file that is not open, has no file', () => {
  show(previewTab('Preview README.md'), [textTab('/work/project/README.md'), textTab('/work/project/docs/README.md')]);
  expect(readPlace(identity)).toMatchObject({ file: null, selection: null, visible: null, preview: false });

  show(previewTab('Preview gone.md'), [textTab('/work/project/README.md')]);
  expect(readPlace(identity)).toMatchObject({ file: null, preview: false });
});

test('the editor behind a preview does not give its lines to the place', () => {
  window.activeTextEditor = fakeEditor('/work/project/README.md', { selection: [2, 0, 4, 0] });
  show(previewTab('Preview README.md'), [textTab('/work/project/README.md')]);

  expect(readPlace(identity)).toMatchObject({ file: '/work/project/README.md', selection: null, visible: null, preview: true });
});

test('a webview that is not a Markdown preview, and a diff, are reported with no file', () => {
  window.activeTextEditor = fakeEditor('/work/project/a.py');
  show({ input: new TabInputWebview('mainThreadWebview-someOther'), label: 'Preview a.py' }, [textTab('/work/project/a.py')]);
  expect(readPlace(identity)).toMatchObject({ file: '/work/project/a.py', preview: false });

  show({ input: new TabInputTextDiff(), label: 'a.py (Working Tree)' });
  expect(readPlace(identity)).toMatchObject({ file: null, preview: false });
});
