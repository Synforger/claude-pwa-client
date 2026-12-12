import { beforeEach, expect, test, vi } from 'vitest';
import { breakpointList } from '../../src/features/breakpointList';
import { debug, SourceBreakpoint, Uri } from '../fakes/vscodeRest';
import { featuresOf, queryEvent } from './support';

vi.mock('vscode', () => import('../fakes/vscodeRest'));

const at = (path: string, line: number, enabled = true, condition?: string) =>
  new SourceBreakpoint({ uri: Uri.file(path), range: { start: { line } } }, enabled, condition);

beforeEach(() => {
  debug.breakpoints = [];
});

test('breakpoints lists the file breakpoints with their lines counted from 1, their condition and whether they are on', async () => {
  const { set, answers } = featuresOf({ breakpointList });
  debug.breakpoints = [at('/work/a.py', 0), at('/work/b.py', 9, false, 'n == 2')];

  await set.handle(queryEvent({ kind: 'breakpoints' }));

  expect(answers).toEqual([
    [
      'q1',
      {
        result: {
          breakpoints: [
            { file: '/work/a.py', line: 1, condition: null, enabled: true },
            { file: '/work/b.py', line: 10, condition: 'n == 2', enabled: false },
          ],
          dropped: 0,
        },
      },
    ],
  ]);
});

test('breakpoints leaves out what is not a breakpoint in a file, and counts what is over the limit', async () => {
  const { set, answers } = featuresOf({ breakpointList });
  const inMemory = new SourceBreakpoint({ uri: { scheme: 'untitled', fsPath: 'Untitled-1' }, range: { start: { line: 0 } } });
  debug.breakpoints = [{ functionName: 'main', enabled: true } as never, inMemory, ...Array.from({ length: 503 }, (_, n) => at('/work/a.py', n))];

  await set.handle(queryEvent({ kind: 'breakpoints' }));

  const { result } = answers[0]![1] as { result: { breakpoints: unknown[]; dropped: number } };
  expect(result.breakpoints).toHaveLength(500);
  expect(result.dropped).toBe(3);
});
