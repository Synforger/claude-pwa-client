// Where the person is in the VS Code window that holds this screen: the last `ide-place` message from the webview of
// the extension, which is the parent of this frame. The screen only shows it. The line a message carries is written by
// the backend, from what the extension sends there itself, so nothing here is sent.
//
// The listening starts when this module is loaded, not when something on the screen mounts: the extension posts the
// place as soon as the frame has loaded, which can be before the first render, and posts again only when it changes.

import { ideWindow } from './ideWindow.js'

let place = null
const listeners = new Set()

// → { window, name, file, selection, visible, preview } of the last message, or null before the first one
export function getIdePlace() {
  return place
}

export function subscribeIdePlace(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

function receive(event) {
  // any page that holds a handle to this one can post to it: only the parent is the editor
  if (event.source !== window.parent || event.data?.type !== 'ide-place') return
  const { window: windowId, name, file, selection, visible, preview } = event.data
  // an extension older than the preview sends none
  place = { window: windowId, name, file, selection, visible, preview: preview === true }
  for (const listener of listeners) listener()
}

// a screen outside VS Code has no editor to hear from
if (typeof window !== 'undefined' && ideWindow()) window.addEventListener('message', receive)
