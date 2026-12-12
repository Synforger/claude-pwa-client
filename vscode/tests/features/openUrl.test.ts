import { beforeEach, expect, test, vi } from 'vitest';
import { openUrl } from '../../src/features/openUrl';
import { env, window } from '../fakes/vscodeRest';
import { actionEvent, featuresOf } from './support';

vi.mock('vscode', () => import('../fakes/vscodeRest'));

beforeEach(() => {
  vi.clearAllMocks();
  window.showWarningMessage.mockResolvedValue(undefined);
});

test('open-url opens the link only when the person presses the button of a modal that shows the whole link', async () => {
  const { set } = featuresOf({ openUrl });
  window.showWarningMessage.mockResolvedValue('Open link');

  await set.handle(actionEvent({ kind: 'open-url', url: 'https://example.com/a?b=1' }));

  const [, options] = window.showWarningMessage.mock.calls[0]!;
  expect(options).toEqual({ modal: true, detail: 'Link: https://example.com/a?b=1' });
  expect(env.openExternal).toHaveBeenCalledOnce();
  expect(String(env.openExternal.mock.calls[0]![0])).toBe('https://example.com/a?b=1');
});

test.each([undefined, 'Cancel'])('open-url opens nothing when the person does not press its button (%s)', async (pressed) => {
  const { set } = featuresOf({ openUrl });
  window.showWarningMessage.mockResolvedValue(pressed);

  await set.handle(actionEvent({ kind: 'open-url', url: 'https://example.com/' }));

  expect(window.showWarningMessage).toHaveBeenCalledOnce();
  expect(env.openExternal).not.toHaveBeenCalled();
  expect(set.lastError).toBeUndefined();
});

test.each(['file:///etc/passwd', 'command:workbench.action.reloadWindow', 'https://example.com/a b', 3, undefined])(
  'open-url asks nothing and opens nothing for %j, which is no http or https address, and keeps it as the last error',
  async (url) => {
    const { set } = featuresOf({ openUrl });
    window.showWarningMessage.mockResolvedValue('Open link');

    await set.handle(actionEvent({ kind: 'open-url', url }));

    expect(window.showWarningMessage).not.toHaveBeenCalled();
    expect(env.openExternal).not.toHaveBeenCalled();
    expect(set.lastError?.kind).toBe('open-url');
  },
);
