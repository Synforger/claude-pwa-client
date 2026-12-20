import { beforeEach, expect, test, vi } from 'vitest';
import { decorateFiles } from '../../src/features/decorateFiles';
import { window } from '../fakes/vscode';
import { actionEvent as event, featuresOf } from './support';

beforeEach(() => vi.clearAllMocks());

/** The provider the feature registered, and what the editor would draw for a file. */
function provider() {
  const registered = window.registerFileDecorationProvider.mock.calls.at(-1)![0] as {
    provideFileDecoration: (uri: { fsPath: string }) => { badge: string; tooltip?: string } | undefined;
    onDidChangeFileDecorations: (listener: (uris: { fsPath: string }[]) => void) => unknown;
  };
  const changes: string[][] = [];
  registered.onDidChangeFileDecorations((uris) => changes.push(uris.map((uri) => uri.fsPath)));
  return { drawn: (path: string) => registered.provideFileDecoration({ fsPath: path }), changes };
}

test('decorate puts the badge and the tooltip on the files and the set it names replaces the one before', async () => {
  const { set } = featuresOf({ decorateFiles });
  const { drawn, changes } = provider();

  await set.handle(
    event({ kind: 'decorate', files: [{ file: '/work/a.py', badge: 'M', tooltip: 'edited' }, { file: '/work/b.py', badge: 'N' }] }),
  );
  expect(drawn('/work/a.py')).toMatchObject({ badge: 'M', tooltip: 'edited' });
  expect(drawn('/work/b.py')).toMatchObject({ badge: 'N', tooltip: undefined });
  expect(drawn('/work/c.py')).toBeUndefined();

  await set.handle(event({ kind: 'decorate', files: [{ file: '/work/c.py', badge: 'X' }] }));

  expect(drawn('/work/a.py')).toBeUndefined();
  expect(drawn('/work/c.py')).toMatchObject({ badge: 'X' });
  // The editor is told about every file that was decorated or is now, so that it draws them again.
  expect(changes.at(-1)!.sort()).toEqual(['/work/a.py', '/work/b.py', '/work/c.py']);
});

test('a badge is cut to two code points, so that a letter outside the first plane is one and is not split', async () => {
  const { set } = featuresOf({ decorateFiles });
  const { drawn } = provider();

  await set.handle(event({ kind: 'decorate', files: [{ file: '/work/a.py', badge: '🙂🙂🙂' }] }));

  expect(drawn('/work/a.py')!.badge).toBe('🙂🙂');
});

test('an empty set takes every badge away, and an entry that is not a file with a badge is passed over', async () => {
  const { set } = featuresOf({ decorateFiles });
  const { drawn } = provider();
  await set.handle(event({ kind: 'decorate', files: [{ file: '/work/a.py', badge: 'M' }] }));

  await set.handle(event({ kind: 'decorate', files: [{ file: '/work/a.py' }, { badge: 'M' }, null, 3] }));
  expect(drawn('/work/a.py')).toBeUndefined();

  await set.handle(event({ kind: 'decorate', files: [{ file: '/work/a.py', badge: 'M' }] }));
  await set.handle(event({ kind: 'decorate', files: [] }));
  expect(drawn('/work/a.py')).toBeUndefined();
});

test('a hand that carries no list of files changes nothing', async () => {
  const { set } = featuresOf({ decorateFiles });
  const { drawn } = provider();
  await set.handle(event({ kind: 'decorate', files: [{ file: '/work/a.py', badge: 'M' }] }));

  await set.handle(event({ kind: 'decorate' }));

  expect(drawn('/work/a.py')).toMatchObject({ badge: 'M' });
});
