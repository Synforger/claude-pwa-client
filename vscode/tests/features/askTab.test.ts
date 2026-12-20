import { beforeEach, expect, test, vi } from 'vitest';
import { askTab } from '../../src/features/askTab';
import { registeredCommands, window } from '../fakes/vscode';
import { featuresOf } from './support';

beforeEach(() => vi.clearAllMocks());

const TAB = { sid: 'ses_x', name: 'the tab' };

/** The command the person runs from the context menu, with the window's backend as `backend`. */
function command() {
  const made = featuresOf({ askTab });
  return { backend: made.backend, run: () => registeredCommands.get('claudePwaClient.askTab')!() as Promise<void> };
}

test('the question is typed first, then the tab is asked of the backend, and the question goes to it with the window', async () => {
  const { backend, run } = command();
  window.showInputBox.mockResolvedValueOnce('why is this slow?');
  backend.talker.mockResolvedValueOnce(TAB as never);

  await run();

  expect(backend.send).toHaveBeenCalledWith('ses_x', '[VS Code 選んだ所について] why is this slow?', { ideWindow: true });
  expect(window.showInformationMessage).toHaveBeenCalledWith('Sent to the tab.');
  expect(window.showInputBox.mock.invocationCallOrder[0]!).toBeLessThan(backend.talker.mock.invocationCallOrder[0]!);
});

test('the command takes no argument and sends nothing the person did not type now: no question, no send', async () => {
  const { backend, run } = command();

  window.showInputBox.mockResolvedValueOnce(undefined);
  await run();
  window.showInputBox.mockResolvedValueOnce('   ');
  await run();

  expect(backend.talker).not.toHaveBeenCalled();
  expect(backend.send).not.toHaveBeenCalled();
});

test('when the window talks to no tab the person is told to talk to one first and nothing is sent', async () => {
  const { backend, run } = command();
  window.showInputBox.mockResolvedValueOnce('question');
  backend.talker.mockResolvedValueOnce(null);

  await run();

  expect(window.showErrorMessage).toHaveBeenCalledWith('Talk to a tab in the side panel first.', 'Try again');
  expect(backend.send).not.toHaveBeenCalled();
});

test('a backend that cannot be asked who the window talks to is the same: nothing is sent', async () => {
  const { backend, run } = command();
  window.showInputBox.mockResolvedValueOnce('question');
  backend.talker.mockRejectedValueOnce(new Error('down'));

  await run();

  expect(backend.send).not.toHaveBeenCalled();
  expect(window.showErrorMessage).toHaveBeenCalledWith('Talk to a tab in the side panel first.', 'Try again');
});

test('a message the tab holds is told as that, and a failure is told with its words; neither says it was sent', async () => {
  const { backend, run } = command();
  backend.talker.mockResolvedValue(TAB as never);

  window.showInputBox.mockResolvedValueOnce('one');
  backend.send.mockResolvedValueOnce({ status: 'held' } as never);
  await run();
  window.showInputBox.mockResolvedValueOnce('two');
  backend.send.mockResolvedValueOnce({ status: 'failed', message: 'no such tab' } as never);
  await run();

  expect(window.showErrorMessage.mock.calls.map((call) => call[0])).toEqual([
    'The tab is waiting for your answer in a window of the client. Answer it, then ask again.',
    'Could not send: no such tab',
  ]);
  expect(window.showInformationMessage).not.toHaveBeenCalled();
});

test('after a failure the person may ask again and the box has what they typed', async () => {
  const { backend, run } = command();
  backend.talker.mockResolvedValue(TAB as never);
  backend.send.mockResolvedValueOnce({ status: 'failed', message: 'down' } as never);
  window.showInputBox.mockResolvedValueOnce('my question').mockResolvedValueOnce('my question');
  window.showErrorMessage.mockResolvedValueOnce('Try again');

  await run();

  expect(window.showInputBox.mock.calls[1]![0]).toMatchObject({ value: 'my question' });
  expect(backend.send).toHaveBeenCalledTimes(2);
  expect(window.showInformationMessage).toHaveBeenCalledTimes(1);
});
