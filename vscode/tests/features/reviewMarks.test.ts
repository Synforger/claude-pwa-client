import { beforeEach, expect, test, vi } from 'vitest';
import { reviewMarks } from '../../src/features/reviewMarks';
import {
  commands,
  diagnosticCollections,
  documents,
  fakeDocument,
  languages,
  Position,
  Range,
  Uri,
  workspace,
} from '../fakes/vscode';
import { actionEvent as event, featuresOf } from './support';

const FILE = '/work/a.py';

beforeEach(() => {
  vi.clearAllMocks();
  diagnosticCollections.length = 0;
  for (const path of Object.keys(documents)) {
    delete documents[path];
  }
  documents[FILE] = fakeDocument(FILE);
  documents['/work/b.py'] = fakeDocument('/work/b.py');
});

/** The window with the feature made, and the providers it handed the editor. */
function window() {
  const made = featuresOf({ reviewMarks });
  const provider = (register: typeof languages.registerCodeLensProvider) => register.mock.calls.at(-1)![1] as any;
  return {
    ...made,
    problems: diagnosticCollections.at(-1)!,
    lenses: provider(languages.registerCodeLensProvider),
    hints: provider(languages.registerInlayHintsProvider),
    hovers: provider(languages.registerHoverProvider),
  };
}

const document = (path: string) => fakeDocument(path);
const titles = (lenses: { command: { title: string } }[]) => lenses.map((lens) => lens.command.title);
const labels = (hints: { label: string }[]) => hints.map((hint) => hint.label);
const wholeScreen = { start: { line: 0 }, end: { line: 99 } };

test('review puts the items in the problems list of the file as they are named and replaces the list the next time', async () => {
  const { set, problems } = window();
  await set.handle(
    event({
      kind: 'review',
      file: FILE,
      items: [
        { start: 3, end: 5, severity: 'error', message: 'no check' },
        { start: 9, end: 9, severity: 'hint', message: 'name it' },
      ],
    }),
  );

  const [first, second] = problems.of(FILE)!;
  expect(problems.of(FILE)).toHaveLength(2);
  expect(first).toMatchObject({ message: 'no check', severity: 0, source: 'claude-pwa-client' });
  expect(first!.range).toEqual(new Range(2, 0, 4, 20));
  expect(second).toMatchObject({ message: 'name it', severity: 3 });

  await set.handle(
    event({ kind: 'review', file: FILE, items: [{ start: 1, end: 1, severity: 'warning', message: 'again' }] }),
  );
  expect(problems.of(FILE)!.map((item) => item.message)).toEqual(['again']);
  expect(problems.of(FILE)![0]!.severity).toBe(1);
});

test('review with no items takes the file out of the list and leaves the others', async () => {
  const { set, problems } = window();
  const items = [{ start: 1, end: 1, severity: 'info', message: 'x' }];
  await set.handle(event({ kind: 'review', file: FILE, items }));
  await set.handle(event({ kind: 'review', file: '/work/b.py', items }));

  await set.handle(event({ kind: 'review', file: FILE, items: [] }));

  expect(problems.files()).toEqual(['/work/b.py']);
  expect(workspace.openTextDocument).toHaveBeenCalledTimes(2);
});

test('review of a file that is not there is a failure the window keeps, and the list stays as it was', async () => {
  const { set, problems, onFailure } = window();
  const items = [{ start: 1, end: 1, severity: 'info', message: 'x' }];
  await set.handle(event({ kind: 'review', file: '/work/gone.py', items }));

  expect(problems.files()).toEqual([]);
  expect(set.lastError).toEqual({ kind: 'review', message: expect.stringContaining('/work/gone.py') });
  expect(onFailure).toHaveBeenCalledOnce();
});

test.each([
  ['an item with a severity of the editor', { start: 1, end: 1, severity: 2, message: 'x' }],
  ['an item with no lines', { severity: 'info', message: 'x' }],
  ['an item with no message', { start: 1, end: 1, severity: 'info' }],
])('review with %s changes nothing: a list is replaced whole or not at all', async (_name, item) => {
  const { set, problems } = window();
  const good = { start: 1, end: 1, severity: 'info', message: 'kept' };
  await set.handle(event({ kind: 'review', file: FILE, items: [good] }));

  await set.handle(event({ kind: 'review', file: FILE, items: [good, item] }));

  expect(problems.of(FILE)!.map((shown) => shown.message)).toEqual(['kept']);
});

test('a second lens on a line takes the first one place, and a lens shows only in its own file', async () => {
  const { set, lenses } = window();
  await set.handle(event({ kind: 'lens', file: FILE, line: 4, text: 'first' }));
  await set.handle(event({ kind: 'lens', file: FILE, line: 7, text: 'other line' }));
  await set.handle(event({ kind: 'lens', file: FILE, line: 4, text: 'second' }));
  await set.handle(event({ kind: 'lens', file: '/work/b.py', line: 4, text: 'other file' }));

  const shown = lenses.provideCodeLenses(document(FILE));
  expect(titles(shown)).toEqual(['second', 'other line']);
  expect(shown[0].range).toEqual(new Range(3, 0, 3, 0));
  expect(titles(lenses.provideCodeLenses(document('/work/b.py')))).toEqual(['other file']);
});

test('a lens carries the command that does nothing, which is registered once', async () => {
  const { set, lenses } = window();
  await set.handle(event({ kind: 'lens', file: FILE, line: 1, text: 'look' }));

  const [lens] = lenses.provideCodeLenses(document(FILE));
  const [registered, run] = commands.registerCommand.mock.calls[0]!;
  expect(lens.command.command).toBe(registered);
  expect((run as () => unknown)()).toBeUndefined();
  expect(commands.registerCommand).toHaveBeenCalledOnce();
});

test('a second hint at a position takes the first one place, and hints are given for the lines asked for', async () => {
  const { set, hints } = window();
  await set.handle(event({ kind: 'hint', file: FILE, line: 2, column: 5, text: 'first' }));
  await set.handle(event({ kind: 'hint', file: FILE, line: 2, column: 9, text: 'same line' }));
  await set.handle(event({ kind: 'hint', file: FILE, line: 2, column: 5, text: 'second' }));
  await set.handle(event({ kind: 'hint', file: FILE, line: 30, column: 1, text: 'far' }));

  const shown = hints.provideInlayHints(document(FILE), { start: { line: 0 }, end: { line: 9 } });
  expect(labels(shown)).toEqual(['second', 'same line']);
  expect(shown[0].position).toEqual(new Position(1, 4));
  expect(labels(hints.provideInlayHints(document(FILE), wholeScreen))).toEqual(['second', 'same line', 'far']);
});

test('a second hover on the same lines takes the first one place, and lines that overlap give both texts', async () => {
  const { set, hovers } = window();
  await set.handle(event({ kind: 'hover', file: FILE, start: 3, end: 6, text: 'first' }));
  await set.handle(event({ kind: 'hover', file: FILE, start: 5, end: 8, text: 'overlap' }));
  await set.handle(event({ kind: 'hover', file: FILE, start: 3, end: 6, text: 'second' }));

  const texts = (line: number) =>
    hovers.provideHover(document(FILE), new Position(line, 0))?.contents.map((text: { value: string }) => text.value);
  expect(texts(4)).toEqual(['text:second', 'text:overlap']);
  expect(hovers.provideHover(document(FILE), new Position(4, 0)).range).toEqual(new Range(2, 0, 5, 20));
  expect(texts(2)).toEqual(['text:second']);
  expect(texts(1)).toBeUndefined();
  expect(texts(6)).toEqual(['text:overlap']);
  expect(texts(8)).toBeUndefined();
});

test('a hover is plain text that no link, HTML or picture of it is read from', async () => {
  const { set, hovers } = window();
  await set.handle(
    event({ kind: 'hover', file: FILE, start: 1, end: 1, text: 'see ![](https://x.test/a.png) and ![a][b] <b>this</b>' }),
  );

  const [text] = hovers.provideHover(document(FILE), new Position(0, 0)).contents;
  expect(text).toMatchObject({ isTrusted: false, supportHtml: false, value: 'text:see  and  <b>this</b>' });
});

test('review-clear with a file takes that file off in all four places and leaves the others', async () => {
  const { set, problems, lenses, hints, hovers } = window();
  const items = [{ start: 1, end: 1, severity: 'info', message: 'x' }];
  for (const file of [FILE, '/work/b.py']) {
    await set.handle(event({ kind: 'review', file, items }));
    await set.handle(event({ kind: 'lens', file, line: 1, text: 'l' }));
    await set.handle(event({ kind: 'hint', file, line: 1, column: 1, text: 'h' }));
    await set.handle(event({ kind: 'hover', file, start: 1, end: 1, text: 't' }));
  }

  await set.handle(event({ kind: 'review-clear', file: FILE }));

  expect(problems.files()).toEqual(['/work/b.py']);
  expect(lenses.provideCodeLenses(document(FILE))).toEqual([]);
  expect(hints.provideInlayHints(document(FILE), wholeScreen)).toEqual([]);
  expect(hovers.provideHover(document(FILE), new Position(0, 0))).toBeUndefined();
  expect(lenses.provideCodeLenses(document('/work/b.py'))).toHaveLength(1);
  expect(hints.provideInlayHints(document('/work/b.py'), wholeScreen)).toHaveLength(1);
  expect(hovers.provideHover(document('/work/b.py'), new Position(0, 0))).toBeDefined();
});

test.each([[{}], [{ file: null }]])('review-clear with no file (%j) takes every file off', async (args) => {
  const { set, problems, lenses } = window();
  await set.handle(event({ kind: 'review', file: FILE, items: [{ start: 1, end: 1, severity: 'info', message: 'x' }] }));
  await set.handle(event({ kind: 'lens', file: '/work/b.py', line: 1, text: 'l' }));

  await set.handle(event({ kind: 'review-clear', ...args }));

  expect(problems.files()).toEqual([]);
  expect(lenses.provideCodeLenses(document('/work/b.py'))).toEqual([]);
});

test('review-clear that names a file in a shape that is not one takes nothing off', async () => {
  const { set, problems, lenses } = window();
  await set.handle(event({ kind: 'review', file: FILE, items: [{ start: 1, end: 1, severity: 'info', message: 'x' }] }));
  await set.handle(event({ kind: 'lens', file: FILE, line: 1, text: 'l' }));

  await set.handle(event({ kind: 'review-clear', file: 5 }));
  await set.handle(event({ kind: 'review-clear', file: '' }));

  expect(problems.files()).toEqual([FILE]);
  expect(lenses.provideCodeLenses(document(FILE))).toHaveLength(1);
});

test('the editor is asked for lenses and hints again after each change, and a hand that is not its shape changes nothing', async () => {
  const { set, lenses, hints } = window();
  const lensesAsked = vi.fn();
  const hintsAsked = vi.fn();
  lenses.onDidChangeCodeLenses(lensesAsked);
  hints.onDidChangeInlayHints(hintsAsked);

  await set.handle(event({ kind: 'lens', file: FILE, line: 1, text: 'l' }));
  await set.handle(event({ kind: 'review-clear', file: FILE }));
  expect([lensesAsked.mock.calls.length, hintsAsked.mock.calls.length]).toEqual([2, 2]);

  await set.handle(event({ kind: 'lens', file: FILE, line: 0, text: 'l' }));
  await set.handle(event({ kind: 'lens', line: 1, text: 'l' }));
  await set.handle(event({ kind: 'hint', file: FILE, line: 1, text: 'no column' }));
  await set.handle(event({ kind: 'hover', file: FILE, start: 1 }));
  expect([lensesAsked.mock.calls.length, hintsAsked.mock.calls.length]).toEqual([2, 2]);
  expect(lenses.provideCodeLenses(document(FILE))).toEqual([]);
});

test('a window that closes lets go of what the feature kept', () => {
  const { kept } = window();
  kept.forEach((part) => part.dispose());
  expect(diagnosticCollections.at(-1)!.dispose).toHaveBeenCalledOnce();
  expect(commands.registerCommand.mock.results[0]!.value.dispose).toHaveBeenCalledOnce();
  expect(Uri.file(FILE).fsPath).toBe(FILE);
});
