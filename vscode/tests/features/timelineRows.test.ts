import { beforeEach, expect, test, vi } from 'vitest';
import { timelineRows } from '../../src/features/timelineRows';
import { registerTimelineProvider, timelineProviders } from '../fakes/vscodeRest';
import { actionEvent, featuresOf } from './support';

vi.mock('vscode', () => import('../fakes/vscodeRest'));

beforeEach(() => {
  vi.clearAllMocks();
  timelineProviders.clear();
});

const rowsOf = (path: string) => timelineProviders.get('claudePwaClient.tab')!.provider.provideTimeline({ fsPath: path }).items;

test('timeline registers the source Tab at the first set and gives that file the rows newest first, the detail as the tooltip', async () => {
  const { set } = featuresOf({ timelineRows });
  expect(registerTimelineProvider).not.toHaveBeenCalled();

  await set.handle(
    actionEvent({
      kind: 'timeline',
      file: '/work/a.py',
      items: [
        { at: '2026-12-12T09:00:00Z', label: 'first look', detail: 'read it' },
        { at: '2026-12-12T10:30:00Z', label: 'second look' },
      ],
    }),
  );

  expect(timelineProviders.get('claudePwaClient.tab')).toMatchObject({ label: 'Tab', scheme: 'file' });
  expect(rowsOf('/work/a.py')).toMatchObject([
    { label: 'second look', timestamp: Date.parse('2026-12-12T10:30:00Z'), tooltip: '' },
    { label: 'first look', timestamp: Date.parse('2026-12-12T09:00:00Z'), tooltip: 'read it' },
  ]);
  expect(rowsOf('/work/b.py')).toEqual([]);
});

test('a set replaces the rows of that file only, an empty set takes them away, and the Timeline is told the file changed', async () => {
  const { set } = featuresOf({ timelineRows });
  await set.handle(actionEvent({ kind: 'timeline', file: '/work/a.py', items: [{ at: '2026-12-12T09:00:00Z', label: 'a1' }] }));
  await set.handle(actionEvent({ kind: 'timeline', file: '/work/b.py', items: [{ at: '2026-12-12T09:00:00Z', label: 'b1' }] }));
  const told: unknown[] = [];
  (timelineProviders.get('claudePwaClient.tab')!.provider.onDidChangeTimeline as (l: (u: unknown) => void) => void)((uri) => told.push(uri));

  await set.handle(actionEvent({ kind: 'timeline', file: '/work/a.py', items: [{ at: '2026-12-12T11:00:00Z', label: 'a2' }] }));
  await set.handle(actionEvent({ kind: 'timeline', file: '/work/b.py', items: [] }));

  expect(rowsOf('/work/a.py')).toMatchObject([{ label: 'a2' }]);
  expect(rowsOf('/work/b.py')).toEqual([]);
  expect(told).toMatchObject([{ fsPath: '/work/a.py' }, { fsPath: '/work/b.py' }]);
  expect(registerTimelineProvider).toHaveBeenCalledOnce();
});

test('rows that are not the shape change nothing and register nothing', async () => {
  const { set } = featuresOf({ timelineRows });

  await set.handle(actionEvent({ kind: 'timeline', file: '/work/a.py', items: [{ at: 'yesterday', label: 'x' }] }));
  await set.handle(actionEvent({ kind: 'timeline', file: '/work/a.py', items: [{ at: '2026-12-12T09:00:00Z' }] }));
  await set.handle(actionEvent({ kind: 'timeline', items: [] }));
  await set.handle(actionEvent({ kind: 'timeline', file: '/work/a.py' }));

  expect(registerTimelineProvider).not.toHaveBeenCalled();
});
