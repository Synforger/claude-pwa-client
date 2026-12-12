import { beforeEach, expect, test, vi } from 'vitest';
import { diffProposal } from '../../src/features/diffProposal';
import { commands, contentProviders } from '../fakes/vscode';
import { actionEvent as event, featuresOf } from './support';

type Shown = { scheme: string; path: string; fsPath: string };

/** The text the editor reads for the right side of the `index`-th diff that was opened. */
function rightText(index: number): string {
  const right = commands.executeCommand.mock.calls[index]![2] as Shown;
  return contentProviders.get(right.scheme)!.provideTextDocumentContent(right);
}

beforeEach(() => {
  vi.clearAllMocks();
  contentProviders.clear();
});

test('diff shows the file and the proposal side by side under the title, without taking the focus', async () => {
  const { set } = featuresOf({ diffProposal });

  await set.handle(event({ kind: 'diff', file: '/work/a.py', proposal: 'x = 2\n', title: 'rename x' }));

  expect(commands.executeCommand).toHaveBeenCalledTimes(1);
  const [command, left, right, title, options] = commands.executeCommand.mock.calls[0]!;
  expect(command).toBe('vscode.diff');
  expect(left).toMatchObject({ scheme: 'file', fsPath: '/work/a.py' });
  expect(right).toMatchObject({ scheme: 'tab-proposal' });
  expect((right as Shown).path.endsWith('/a.py')).toBe(true);
  expect(title).toBe('rename x');
  expect(options).toEqual({ preserveFocus: true });
  expect(rightText(0)).toBe('x = 2\n');
});

test('two proposals for one file in a row keep their own right sides and share the left side', async () => {
  const { set } = featuresOf({ diffProposal });

  await set.handle(event({ kind: 'diff', file: '/work/a.py', proposal: 'first\n', title: 'one' }));
  await set.handle(event({ kind: 'diff', file: '/work/a.py', proposal: 'second\n', title: 'two' }));

  const [one, two] = commands.executeCommand.mock.calls.map((call) => call.slice(1, 4)) as [unknown, Shown, string][];
  expect(one![1]!.path).not.toBe(two![1]!.path);
  expect(one![0]).toMatchObject({ fsPath: '/work/a.py' });
  expect(two![0]).toMatchObject({ fsPath: '/work/a.py' });
  // The first one is read after the second was shown, which is when a window gets it mixed up.
  expect(rightText(0)).toBe('first\n');
  expect(rightText(1)).toBe('second\n');
});

test('two proposals sent in the same breath are shown one after the other, each with its own text', async () => {
  const { set } = featuresOf({ diffProposal });

  await Promise.all([
    set.handle(event({ kind: 'diff', file: '/work/a.py', proposal: 'first\n', title: 'one' })),
    set.handle(event({ kind: 'diff', file: '/work/a.py', proposal: 'second\n', title: 'two' })),
  ]);

  expect(commands.executeCommand.mock.calls.map((call) => call[3])).toEqual(['one', 'two']);
  expect([rightText(0), rightText(1)]).toEqual(['first\n', 'second\n']);
});

test('a proposal with no title is named after the file', async () => {
  const { set } = featuresOf({ diffProposal });

  await set.handle(event({ kind: 'diff', file: '/work/src/a.py', proposal: '' }));

  expect(commands.executeCommand.mock.calls[0]![3]).toBe('a.py (proposal)');
  expect(rightText(0)).toBe('');
});

test('a hand with no file or no proposal text opens nothing', async () => {
  const { set } = featuresOf({ diffProposal });

  await set.handle(event({ kind: 'diff', proposal: 'x' }));
  await set.handle(event({ kind: 'diff', file: '/work/a.py' }));
  await set.handle(event({ kind: 'diff', file: '/work/a.py', proposal: 3 }));

  expect(commands.executeCommand).not.toHaveBeenCalled();
});

test('only the latest proposals are kept, and one that is gone says so instead of showing an empty side', async () => {
  const { set } = featuresOf({ diffProposal });
  for (let count = 0; count < 31; count += 1) {
    await set.handle(event({ kind: 'diff', file: '/work/a.py', proposal: `text ${count}`, title: `t${count}` }));
  }

  expect(() => rightText(0)).toThrow('no longer kept');
  expect(rightText(1)).toBe('text 1');
  expect(rightText(30)).toBe('text 30');
});

test('the provider goes away with the window', () => {
  const { kept } = featuresOf({ diffProposal });

  kept.forEach((part) => part.dispose());

  expect(contentProviders.size).toBe(0);
});

test('a diff the editor cannot open is the last error of the window', async () => {
  const { set, onFailure } = featuresOf({ diffProposal });
  commands.executeCommand.mockRejectedValueOnce(new Error('file not found'));

  await set.handle(event({ kind: 'diff', file: '/work/gone.py', proposal: 'x' }));

  expect(set.lastError).toEqual({ kind: 'diff', message: 'file not found' });
  expect(onFailure).toHaveBeenCalled();
});
