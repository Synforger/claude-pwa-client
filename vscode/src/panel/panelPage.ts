/**
 * The page of the side panel: the client's screen in a frame, and a small script that passes the window's place from
 * the extension into the frame.
 */
import type { Place } from '../place/place';
import type { WindowIdentity } from '../window/identity';

/** The message the frame's script sends the extension each time the client's screen has loaded. */
export const FRAME_LOADED = 'frame-loaded';

/** What the client's screen is told about the window it is shown in. */
export type PlaceMessage = { type: 'ide-place'; window: string } & Omit<Place, 'folder'>;

export function placeMessage(windowId: string, { name, file, selection, visible, preview }: Place): PlaceMessage {
  return { type: 'ide-place', window: windowId, name, file, selection, visible, preview };
}

/** The client's address, saying which window is asking: messages sent from that screen carry the window's id. */
export function screenUrl(baseUrl: string, window: WindowIdentity): string {
  const url = new URL(baseUrl);
  url.searchParams.set('ide_window', window.id);
  url.searchParams.set('ide_name', window.name);
  return url.href;
}

/** `nonce` lets exactly this page's style and script run; a new one also makes the editor load the page again. */
export function panelPage(frameUrl: string, nonce: string): string {
  const origin = new URL(frameUrl).origin;
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; frame-src ${origin}; style-src 'nonce-${nonce}'; script-src 'nonce-${nonce}'">
<style nonce="${nonce}">
html, body { height: 100%; margin: 0; padding: 0; overflow: hidden; }
iframe { display: block; width: 100%; height: 100%; border: 0; }
</style>
</head>
<body>
<iframe id="client" title="Claude PWA Client" src="${escapeAttribute(frameUrl)}" allow="clipboard-read; clipboard-write"></iframe>
<script nonce="${nonce}">
const editor = acquireVsCodeApi();
const frame = document.getElementById('client');
frame.addEventListener('load', () => editor.postMessage({ type: '${FRAME_LOADED}' }));
window.addEventListener('message', (event) => {
  // Only the extension's messages go into the frame, never the frame's own.
  if (event.source !== frame.contentWindow && event.data?.type === 'ide-place') {
    frame.contentWindow.postMessage(event.data, ${JSON.stringify(origin)});
  }
});
</script>
</body>
</html>`;
}

function escapeAttribute(value: string): string {
  return value.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
}
