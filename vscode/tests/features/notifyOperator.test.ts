import { beforeEach, expect, test, vi } from 'vitest';
import { notifyOperator } from '../../src/features/notifyOperator';
import { window } from '../fakes/vscode';
import { actionEvent as event, featuresOf } from './support';

beforeEach(() => vi.clearAllMocks());

test('notify shows the text as an information, a warning or an error by its level, information when none is named', async () => {
  const { set } = featuresOf({ notifyOperator });

  await set.handle(event({ kind: 'notify', text: 'built', level: 'info' }));
  await set.handle(event({ kind: 'notify', text: 'slow', level: 'warn' }));
  await set.handle(event({ kind: 'notify', text: 'broken', level: 'error' }));
  await set.handle(event({ kind: 'notify', text: 'no level' }));

  expect(window.showInformationMessage.mock.calls).toEqual([['built'], ['no level']]);
  expect(window.showWarningMessage.mock.calls).toEqual([['slow']]);
  expect(window.showErrorMessage.mock.calls).toEqual([['broken']]);
});

test('notify does not wait for the person to close the message, so that the hands after it are carried out', async () => {
  const { set } = featuresOf({ notifyOperator });
  window.showErrorMessage.mockReturnValueOnce(new Promise(() => {}));

  await set.handle(event({ kind: 'notify', text: 'stays on screen', level: 'error' }));
  await set.handle(event({ kind: 'notify', text: 'next' }));

  expect(window.showInformationMessage).toHaveBeenCalledWith('next');
});

test('the words of a tab are plain text: a link written in them is not one', async () => {
  const { set } = featuresOf({ notifyOperator });

  await set.handle(event({ kind: 'notify', text: 'see [the page](https://example.com/x)' }));

  const shown = window.showInformationMessage.mock.calls[0]![0] as string;
  expect(shown).not.toContain('](');
  expect(shown.replace('​', '')).toBe('see [the page](https://example.com/x)');
});

test('a notify with no text shows nothing', async () => {
  const { set } = featuresOf({ notifyOperator });

  await set.handle(event({ kind: 'notify', text: '' }));
  await set.handle(event({ kind: 'notify' }));

  expect(window.showInformationMessage).not.toHaveBeenCalled();
});
