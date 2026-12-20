import { readFileSync } from 'node:fs';
import { beforeEach, expect, test, vi } from 'vitest';
import { noteLines } from '../../src/features/noteLines';
import { REPLY_COMMAND } from '../../src/features/noteReply';
import { commentThreads, registeredCommands, window } from '../fakes/vscode';
import { actionEvent as event, featuresOf } from './support';

const NOTE = { kind: 'note', file: '/work/a.py', line: 12, text: 'why this loop?', id: 'a1b2c3d4e5f6', tab: 'ses_x' };

beforeEach(() => {
  vi.clearAllMocks();
  commentThreads.length = 0;
  registeredCommands.clear();
});

/** The reply button of a thread, pressed with `text` in its box: what the editor runs. */
function press(thread: unknown, text: string): Promise<unknown> {
  return registeredCommands.get(REPLY_COMMAND)!({ thread, text }) as Promise<unknown>;
}

test('note shows the words as plain text beside its line, open, written by the tab', async () => {
  const { set } = featuresOf({ noteLines });

  await set.handle(event(NOTE));

  expect(commentThreads).toHaveLength(1);
  const [thread] = commentThreads;
  expect(thread!.uri.fsPath).toBe('/work/a.py');
  expect([thread!.range.startLine, thread!.range.endLine]).toEqual([11, 11]);
  expect(thread!.collapsibleState).toBe(1);
  expect(thread!.comments).toEqual([{ body: 'why this loop?', mode: 1, author: { name: 'Tab' } }]);
});

test('a note at the same place replaces the one there, and another place keeps it', async () => {
  const { set } = featuresOf({ noteLines });

  await set.handle(event(NOTE));
  await set.handle(event({ ...NOTE, text: 'second words' }));
  await set.handle(event({ ...NOTE, id: 'ffffffffffff', line: 20 }));

  const [first, second, other] = commentThreads;
  expect(first!.dispose).toHaveBeenCalledOnce();
  expect(second!.dispose).not.toHaveBeenCalled();
  expect(second!.comments[0]!.body).toBe('second words');
  expect(other!.dispose).not.toHaveBeenCalled();
});

test('note-clear takes the notes off the file it names, or off every file when it names none', async () => {
  const { set } = featuresOf({ noteLines });
  await set.handle(event(NOTE));
  await set.handle(event({ ...NOTE, id: 'bbbbbbbbbbbb', file: '/work/b.py' }));
  const [a, b] = commentThreads;

  await set.handle(event({ kind: 'note-clear', file: '/work/a.py' }));
  expect([a!.dispose.mock.calls.length, b!.dispose.mock.calls.length]).toEqual([1, 0]);

  await set.handle(event({ kind: 'note-clear', file: null }));
  expect([a!.dispose.mock.calls.length, b!.dispose.mock.calls.length]).toEqual([1, 1]);
});

test('a note-clear that names a file of another shape clears nothing', async () => {
  const { set } = featuresOf({ noteLines });
  await set.handle(event(NOTE));

  await set.handle(event({ kind: 'note-clear', file: 7 }));

  expect(commentThreads[0]!.dispose).not.toHaveBeenCalled();
});

test.each([
  ['no tab', { tab: undefined }],
  ['no id', { id: undefined }],
  ['a line below 1', { line: 0 }],
  ['no words', { text: '' }],
  ['no file', { file: undefined }],
])('a note with %s shows nothing', async (_name, change) => {
  const { set } = featuresOf({ noteLines });

  await set.handle(event({ ...NOTE, ...change }));

  expect(commentThreads).toHaveLength(0);
});

test('when the window closes its notes go', async () => {
  const { set, kept } = featuresOf({ noteLines });
  await set.handle(event(NOTE));

  kept.forEach((part) => part.dispose());

  expect(commentThreads[0]!.dispose).toHaveBeenCalledOnce();
});

test('a reply goes to the tab that wrote the note, headed by the mark, without moving the window', async () => {
  const { set, backend } = featuresOf({ noteLines });
  await set.handle(event(NOTE));
  const thread = commentThreads[0]!;

  await press(thread, '  because it retries  ');

  expect(backend.send).toHaveBeenCalledExactlyOnceWith(
    'ses_x',
    '[VS Code 注釈 a.py:12 への返事] because it retries',
    { ideWindow: false },
  );
  expect(thread.comments.map((comment) => [comment.author.name, comment.body])).toEqual([
    ['Tab', 'why this loop?'],
    ['You', 'because it retries'],
  ]);
  expect(window.showInformationMessage).toHaveBeenCalledWith('Sent to the tab.');
});

test('a reply the tab keeps for a window of the client is told so, and is shown in the thread', async () => {
  const { set, backend } = featuresOf({ noteLines });
  await set.handle(event(NOTE));
  backend.send.mockResolvedValueOnce({ status: 'held' } as never);
  const thread = commentThreads[0]!;

  await press(thread, 'later');

  expect(window.showInformationMessage).toHaveBeenCalledWith(expect.stringContaining('waits for your answer'));
  expect(thread.comments).toHaveLength(2);
});

test('a reply that failed is shown, not put in the thread, and rejected: the typed words stay in the box', async () => {
  const { set, backend } = featuresOf({ noteLines });
  await set.handle(event(NOTE));
  backend.send.mockResolvedValueOnce({ status: 'failed', message: 'the tab is gone' } as never);
  const thread = commentThreads[0]!;

  await expect(press(thread, 'hello')).rejects.toMatchObject({ name: 'Canceled' });

  expect(window.showErrorMessage).toHaveBeenCalledWith('Could not send your reply: the tab is gone');
  expect(window.showInformationMessage).not.toHaveBeenCalled();
  expect(thread.comments).toHaveLength(1);
  expect(backend.send).toHaveBeenCalledOnce();
});

test.each([
  ['a thread that is not a note of this window', () => ({ comments: [] }), 'hello'],
  ['no words', () => commentThreads[0], '   '],
  ['no thread', () => undefined, 'hello'],
])('a press with %s sends nothing and keeps the box as it is', async (_name, thread, text) => {
  const { set, backend } = featuresOf({ noteLines });
  await set.handle(event(NOTE));

  await expect(press(thread(), text)).rejects.toMatchObject({ name: 'Canceled' });

  expect(backend.send).not.toHaveBeenCalled();
});

test('the reply of a note that was taken off is not sent', async () => {
  const { set, backend } = featuresOf({ noteLines });
  await set.handle(event(NOTE));
  const thread = commentThreads[0]!;
  await set.handle(event({ kind: 'note-clear', file: null }));

  await expect(press(thread, 'too late')).rejects.toMatchObject({ name: 'Canceled' });

  expect(backend.send).not.toHaveBeenCalled();
});

test('the reply command is in no palette and in no menu but the one of the notes', () => {
  const contributes = JSON.parse(readFileSync(new URL('../../package.json', import.meta.url), 'utf8')).contributes;

  type Entry = { command: string };
  const ofReply = (entries: Entry[]) => entries.filter((entry) => entry.command === REPLY_COMMAND);
  const menus = contributes.menus as Record<string, Entry[]>;

  expect(ofReply(contributes.commands)).toEqual([expect.objectContaining({ command: REPLY_COMMAND })]);
  expect(ofReply(menus.commandPalette!)).toEqual([{ command: REPLY_COMMAND, when: 'false' }]);
  expect(ofReply(menus['comments/commentThread/context']!)).toEqual([
    { command: REPLY_COMMAND, group: 'inline', when: 'commentController == claudePwaClient.notes' },
  ]);
  expect(Object.keys(menus).filter((menu) => ofReply(menus[menu]!).length > 0)).toEqual([
    'commandPalette',
    'comments/commentThread/context',
  ]);
});
