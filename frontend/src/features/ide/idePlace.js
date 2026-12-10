// Where the person is in the VS Code window that holds this screen: the last `ide-place` message from the webview of
// the extension, which is the parent of this frame. The screen only shows it. The line a message carries is written by
// the backend, from what the extension sends there itself, so nothing here is sent.

let place = null
const listeners = new Set()

// → { window, name, file, selection, visible } of the last message, or null before the first one
export function getIdePlace() {
  return place
}

export function subscribeIdePlace(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

// → a function that stops listening
export function listenIdePlace(frame) {
  const receive = (event) => {
    // any page that holds a handle to this one can post to it: only the parent is the editor
    if (event.source !== frame.parent || event.data?.type !== 'ide-place') return
    const { window, name, file, selection, visible } = event.data
    place = { window, name, file, selection, visible }
    for (const listener of listeners) listener()
  }
  frame.addEventListener('message', receive)
  return () => frame.removeEventListener('message', receive)
}
