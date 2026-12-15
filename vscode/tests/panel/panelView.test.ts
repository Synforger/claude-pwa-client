import { expect, test, vi } from 'vitest';
import type * as vscode from 'vscode';
import { panelPage, placeMessage, screenUrl } from '../../src/panel/panelPage';
import { PanelView } from '../../src/panel/panelView';
import { fakeView } from '../fakes/vscode';

const identity = { id: 'w1', name: 'my project', folder: '/work/my project' };
const place = { name: 'my project', folder: identity.folder, file: '/a.py', selection: null, visible: { start: 1, end: 9 }, preview: false };
const message = placeMessage('w1', place);

test('the frame shows the client with the window id and name, may use the clipboard, and nothing else may be framed', () => {
  const url = screenUrl('http://127.0.0.1:8766', identity);
  const page = panelPage(url, 'abc');

  expect(url).toBe('http://127.0.0.1:8766/?ide_window=w1&ide_name=my+project');
  expect(page).toContain('src="http://127.0.0.1:8766/?ide_window=w1&amp;ide_name=my+project"');
  expect(page).toContain('allow="clipboard-read; clipboard-write"');
  expect(page).toContain("default-src 'none'; frame-src http://127.0.0.1:8766;");
});

test('each load of the frame sends the current place once', () => {
  const view = fakeView();
  const panel: PanelView = new PanelView(
    () => screenUrl('http://127.0.0.1:8765', identity),
    () => panel.showPlace(message),
  );
  panel.resolveWebviewView(view as unknown as vscode.WebviewView);

  view.send({ type: 'frame-loaded' });
  expect(view.webview.postMessage.mock.calls).toEqual([[message]]);
  view.send({ type: 'frame-loaded' });
  expect(view.webview.postMessage).toHaveBeenCalledTimes(2);
  expect(message).toEqual({
    type: 'ide-place',
    window: 'w1',
    name: 'my project',
    file: '/a.py',
    selection: null,
    visible: { start: 1, end: 9 },
    preview: false,
  });
});

test("the page's script tells of each load and passes only the extension's places into the frame", () => {
  const script = /<script nonce="abc">([\s\S]*)<\/script>/.exec(panelPage('http://127.0.0.1:8765/', 'abc'))![1]!;
  const editor = { postMessage: vi.fn() };
  let loaded = (): void => {};
  let received = (_event: { source: unknown; data: unknown }): void => {};
  const frame = {
    contentWindow: { postMessage: vi.fn() },
    addEventListener: (_name: string, listener: () => void) => (loaded = listener),
  };
  new Function('acquireVsCodeApi', 'document', 'window', script)(
    () => editor,
    { getElementById: () => frame },
    { addEventListener: (_name: string, listener: typeof received) => (received = listener) },
  );

  loaded();
  expect(editor.postMessage.mock.calls).toEqual([[{ type: 'frame-loaded' }]]);
  received({ source: null, data: message });
  received({ source: frame.contentWindow, data: message });
  received({ source: null, data: { type: 'something-else' } });
  expect(frame.contentWindow.postMessage.mock.calls).toEqual([[message, 'http://127.0.0.1:8765']]);
});
