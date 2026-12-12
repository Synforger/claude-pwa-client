import { beforeEach, expect, test, vi } from 'vitest';
import { talkerStatus } from '../../src/features/talkerStatus';
import { window } from '../fakes/vscode';
import { actionEvent as event, featuresOf } from './support';

beforeEach(() => vi.clearAllMocks());

const item = () => window.createStatusBarItem.mock.results.at(-1)!.value as { text: string; tooltip?: string; show: () => void };

test('the item is shown, and says which tab the window talks to each time the stream of hands opens', async () => {
  const { backend, connect } = featuresOf({ talkerStatus });
  backend.talker.mockResolvedValueOnce({ sid: 'ses_x', name: 'the tab' } as never);

  connect();
  await vi.waitFor(() => expect(item().text).toBe('$(comment-discussion) the tab'));

  expect(item().show).toHaveBeenCalled();
  expect(item().tooltip).toContain('the tab');
});

test('the hand talker asks again, and a window that talks to no tab says so', async () => {
  const { set, backend } = featuresOf({ talkerStatus });
  backend.talker.mockResolvedValueOnce({ sid: 'ses_x', name: 'the tab' } as never).mockResolvedValueOnce(null);

  await set.handle(event({ kind: 'talker' }));
  expect(item().text).toBe('$(comment-discussion) the tab');
  await set.handle(event({ kind: 'talker' }));

  expect(item().text).toBe('$(comment) No tab');
  expect(backend.talker).toHaveBeenCalledTimes(2);
});

test('a backend that cannot be asked is shown as not connected', async () => {
  const { set, backend } = featuresOf({ talkerStatus });
  backend.talker.mockRejectedValueOnce(new Error('down'));

  await set.handle(event({ kind: 'talker' }));

  expect(item().text).toBe('$(debug-disconnect) Not connected');
});

test('an answer that comes after a newer one is not shown', async () => {
  const { set, backend, connect } = featuresOf({ talkerStatus });
  let late!: (tab: { sid: string; name: string }) => void;
  backend.talker
    .mockReturnValueOnce(new Promise((resolve) => (late = resolve as typeof late)) as never)
    .mockResolvedValueOnce({ sid: 'ses_new', name: 'new tab' } as never);

  connect();
  await set.handle(event({ kind: 'talker' }));
  late({ sid: 'ses_old', name: 'old tab' });
  await Promise.resolve();

  expect(item().text).toBe('$(comment-discussion) new tab');
});

test('the name of a tab that reads as an icon is shown as the words it is', async () => {
  const { set, backend } = featuresOf({ talkerStatus });
  backend.talker.mockResolvedValueOnce({ sid: 'ses_x', name: '$(alert) tab' } as never);

  await set.handle(event({ kind: 'talker' }));

  expect(item().text).toBe('$(comment-discussion) \\$(alert) tab');
});
