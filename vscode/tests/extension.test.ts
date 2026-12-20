import { afterAll, beforeAll, expect, test, vi } from 'vitest';
import type * as vscode from 'vscode';
import { activate, deactivate } from '../src/extension';
import { startBackend } from './fakes/backend';
import { events, fakeEditor, fakeView, settings, window } from './fakes/vscode';

let backend: Awaited<ReturnType<typeof startBackend>>;
beforeAll(async () => {
  backend = await startBackend();
  settings.url = backend.url;
  window.activeTextEditor = fakeEditor('/work/project/a.py');
});
afterAll(() => backend.stop());

const places = () => backend.requests.filter((request) => request.method === 'PUT');

test('a window reports its place, follows it, does what is asked and says when it closes', async () => {
  activate({ subscriptions: [] } as unknown as vscode.ExtensionContext);

  // The id the backend sees is the one the frame's address carries.
  await vi.waitFor(() => expect(backend.streams).toHaveLength(1));
  const [, provider, options] = window.registerWebviewViewProvider.mock.calls[0]!;
  expect(options).toEqual({ webviewOptions: { retainContextWhenHidden: true } });
  const view = fakeView();
  (provider as vscode.WebviewViewProvider).resolveWebviewView(view as never, {} as never, {} as never);
  const id = new URL(/<iframe [^>]*src="([^"]*)"/.exec(view.webview.html)![1]!.replace(/&amp;/g, '&')).searchParams.get(
    'ide_window',
  )!;
  expect(id).toMatch(/^[A-Za-z0-9_-]{1,64}$/);
  expect(places()[0]).toEqual({
    method: 'PUT',
    path: `/ide/windows/${id}/place`,
    body: {
      name: 'project',
      folder: '/work/project',
      file: '/work/project/a.py',
      selection: null,
      visible: { start: 1, end: 40 },
      preview: false,
      protocol: 2,
    },
  });
  expect(backend.requests.some((request) => request.path === `/ide/windows/${id}/actions`)).toBe(true);

  window.activeTextEditor = fakeEditor('/work/project/b.py', { selection: [4, 0, 6, 3] });
  events.activeEditor.fire(window.activeTextEditor);
  events.selection.fire({});
  await vi.waitFor(() =>
    expect(places().at(-1)!.body).toMatchObject({ file: '/work/project/b.py', selection: { start: 5, end: 7 } }),
  );
  // The place put to the backend and the place posted to the page are two outputs: the stream announces the window
  // again when it opens, which can put the new place before the throttled report posts it, so the post is waited for.
  await vi.waitFor(() =>
    expect(view.webview.postMessage).toHaveBeenLastCalledWith(
      expect.objectContaining({ type: 'ide-place', window: id, file: '/work/project/b.py' }),
    ),
  );

  backend.send({ type: 'ide-action', kind: 'open', args: { file: '/work/project/c.py', start: 3, end: 3 } });
  await vi.waitFor(() => expect(window.showTextDocument).toHaveBeenCalled());

  // Two changes of the address in a row: the window leaves the old backend and ends up with one stream on the new one.
  const moved = await startBackend();
  settings.url = moved.url;
  const changed = { affectsConfiguration: (key: string) => key === 'claudePwaClient.url' };
  events.configuration.fire(changed);
  events.configuration.fire(changed);
  await vi.waitFor(() => expect(moved.requests.filter((request) => request.method === 'DELETE')).toHaveLength(1));
  await vi.waitFor(() => expect(moved.streams.filter((stream) => !stream.closed)).toHaveLength(1));
  expect(backend.requests.at(-1)).toEqual({ method: 'DELETE', path: `/ide/windows/${id}`, body: null });
  expect(view.webview.html).toContain(`src="${moved.url}/?ide_window=${id}`);

  await deactivate();
  expect(moved.requests.at(-1)).toEqual({ method: 'DELETE', path: `/ide/windows/${id}`, body: null });
  await moved.stop();
});

test('a query of a kind no feature takes is answered to the backend as unsupported', async () => {
  const own = await startBackend();
  settings.url = own.url;
  activate({ subscriptions: [] } as unknown as vscode.ExtensionContext);
  await vi.waitFor(() => expect(own.streams).toHaveLength(1));

  own.send({ type: 'ide-query', id: 'q7', kind: 'no-feature-takes-this' });

  await vi.waitFor(() =>
    expect(own.requests.at(-1)).toEqual({
      method: 'POST',
      path: expect.stringMatching(/^\/ide\/windows\/[A-Za-z0-9_-]+\/answers\/q7$/),
      body: { error: 'unsupported', message: expect.any(String) },
    }),
  );
  await deactivate();
  await own.stop();
});

test('the hand that last failed is reported with the window place, and nothing is reported before one fails', async () => {
  const own = await startBackend();
  settings.url = own.url;
  window.showTextDocument.mockRejectedValueOnce(new Error('no such file'));
  activate({ subscriptions: [] } as unknown as vscode.ExtensionContext);
  await vi.waitFor(() => expect(own.streams).toHaveLength(1));
  const reported = () => own.requests.filter((request) => request.method === 'PUT').map((request) => request.body);
  expect(reported().every((place) => !('last_error' in (place as object)))).toBe(true);

  own.send({ type: 'ide-action', kind: 'open', args: { file: '/work/project/gone.py', start: 1 } });

  await vi.waitFor(() =>
    expect(reported().at(-1)).toMatchObject({ protocol: 2, last_error: { kind: 'open', message: 'no such file' } }),
  );
  await deactivate();
  await own.stop();
});
