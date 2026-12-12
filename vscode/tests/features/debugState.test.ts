import { mkdir, mkdtemp, realpath, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { beforeEach, expect, test, vi } from 'vitest';
import { debugState } from '../../src/features/debugState';
import { debug, fakeSession, Uri, workspace } from '../fakes/vscodeRest';
import { featuresOf, queryEvent } from './support';

vi.mock('vscode', () => import('../fakes/vscodeRest'));

let folder: string;
let outside: string;

beforeEach(async () => {
  vi.clearAllMocks();
  const root = await realpath(await mkdtemp(join(tmpdir(), 'debug-state-')));
  folder = join(root, 'project');
  outside = join(root, 'elsewhere');
  await mkdir(folder);
  await mkdir(outside);
  for (const file of [join(folder, 'a.py'), join(folder, 'b.py'), join(outside, 'x.py')]) {
    await writeFile(file, '');
  }
  workspace.workspaceFolders = [{ name: 'project', uri: Uri.file(folder) }];
  debug.activeDebugSession = undefined;
  debug.activeStackItem = undefined;
});

/** A debug session stopped on thread 1, with the frames and the variables of its scope. */
function stoppedAt(frames: { id: number; name: string; path?: string; line: number }[], variables: unknown[] = []) {
  const session = fakeSession({
    stackTrace: {
      stackFrames: frames.map(({ path, ...frame }) => ({ ...frame, source: path ? { path } : undefined })),
      totalFrames: frames.length,
    },
    scopes: {
      scopes: [
        { name: 'Locals', variablesReference: 10, expensive: false },
        { name: 'Globals', variablesReference: 11, expensive: true },
      ],
    },
    variables: (args: { variablesReference: number }) => ({ variables: args.variablesReference === 10 ? variables : [] }),
  });
  debug.activeDebugSession = session;
  debug.activeStackItem = { session: { id: session.id }, threadId: 1 };
  return session;
}

async function ask(file: string) {
  const { set, answers } = featuresOf({ debugState });
  await set.handle(queryEvent({ kind: 'debug-state', file }));
  return answers[0]![1];
}

test('debug-state gives the frames, and the variables of the top frame when it is stopped in the file named', async () => {
  const session = stoppedAt(
    [{ id: 7, name: 'run', path: join(folder, 'a.py'), line: 12 }, { id: 8, name: 'main', path: join(folder, 'b.py'), line: 3 }],
    [{ name: 'count', value: '3', type: 'int' }, { name: 'text', value: 'x'.repeat(300) }],
  );

  const answer = await ask(join(folder, 'a.py'));

  expect(answer).toEqual({
    result: {
      stopped: true,
      frames: [
        { name: 'run', file: join(folder, 'a.py'), line: 12 },
        { name: 'main', file: join(folder, 'b.py'), line: 3 },
      ],
      variables: [
        { name: 'count', value: '3', type: 'int' },
        { name: 'text', value: 'x'.repeat(200), type: null },
      ],
      dropped: 0,
    },
  });
  // The scope that is costly to read is not read, and the variables are asked of the top frame only.
  expect(session.customRequest).toHaveBeenCalledWith('scopes', { frameId: 7 });
  expect(session.customRequest).not.toHaveBeenCalledWith('variables', { variablesReference: 11 });
});

test('debug-state tells no variable when the top frame is in another file than the one named, and asks the adapter for none', async () => {
  const session = stoppedAt([{ id: 7, name: 'run', path: join(folder, 'b.py'), line: 12 }], [{ name: 'secret', value: '1' }]);

  const answer = await ask(join(folder, 'a.py'));

  expect(answer).toMatchObject({ result: { stopped: true, variables: [], frames: [{ name: 'run' }] } });
  expect(session.customRequest.mock.calls.map(([command]) => command)).toEqual(['stackTrace']);
});

test('debug-state counts what it leaves out: frames past the limit, frames with no path, variables past the limit', async () => {
  const frames = [
    { id: 1, name: 'run', path: join(folder, 'a.py'), line: 1 },
    { id: 2, name: 'generated', line: 2 },
  ];
  const session = stoppedAt(frames, Array.from({ length: 53 }, (_, n) => ({ name: `v${n}`, value: String(n) })));
  session.customRequest.mockImplementationOnce(async () => ({
    stackFrames: [
      { id: 1, name: 'run', source: { path: join(folder, 'a.py') }, line: 1 },
      { id: 2, name: 'generated', source: { sourceReference: 4 }, line: 2 },
    ],
    totalFrames: 60,
  }));

  const answer = (await ask(join(folder, 'a.py'))) as { result: { frames: unknown[]; variables: unknown[]; dropped: number } };

  expect(answer.result.frames).toHaveLength(1);
  expect(answer.result.variables).toHaveLength(50);
  expect(answer.result.dropped).toBe(58 + 1 + 3);
});

test('debug-state says it is not stopped when there is no session, no stopped thread, or the thread runs', async () => {
  expect(await ask(join(folder, 'a.py'))).toEqual({ result: { stopped: false, frames: [], variables: [], dropped: 0 } });
  const session = stoppedAt([]);
  session.customRequest.mockRejectedValueOnce(new Error('thread is running'));
  expect(await ask(join(folder, 'a.py'))).toMatchObject({ result: { stopped: false } });
});

test('debug-state fails for a file outside the folders of the window, a link that leads out of them, and a window with no folder', async () => {
  const session = stoppedAt([{ id: 1, name: 'run', path: join(outside, 'x.py'), line: 1 }], [{ name: 'key', value: 'k' }]);
  await symlink(join(outside, 'x.py'), join(folder, 'link.py'));

  const refused = async (file: string) => ((await ask(file)) as { error: string }).error;
  expect(await refused(join(outside, 'x.py'))).toBe('failed');
  expect(await refused(join(folder, 'link.py'))).toBe('failed');
  workspace.workspaceFolders = undefined;
  expect(await refused(join(folder, 'a.py'))).toBe('failed');
  expect(session.customRequest).not.toHaveBeenCalled();
});
