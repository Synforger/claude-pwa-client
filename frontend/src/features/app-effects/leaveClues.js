// Watches what the finger, the keyboard and the window did just before a field lost the focus, and feeds it into
// keyboardHistory.js so that the line written as the focus leaves (useKeyboardLog.js) can tell a tap on something
// that takes no focus, a keyboard going down, the window or the page leaving and a focus that WebKit moved by itself
// apart. Used by `watchKeyboard`.
//
//   last pointer     the last `pointerdown` / `pointerup` / `touchstart` / `touchend`: its type and the element it was on
//   last input       the last `beforeinput`: its `inputType` (a fixed word of the browser, never the typed text)
//   viewport resize  the last change of the visual viewport's height: from and to
//   screen events    `window-blur`, `window-focus`, `page-hidden`, `page-shown`, `pagehide`, `pageshow`, `page-frozen`,
//                    `page-resumed`
//
// Only names, kinds, numbers and seconds are kept; what the user typed never is.
const POINTER_EVENT_TYPES = ['pointerdown', 'pointerup', 'touchstart', 'touchend']
// The nearest element that a tap means (a button, a link, a part with a test id), else the element itself.
const TAPPED_PART_SELECTOR = '[data-testid], button, a, [role="button"]'
// The version of the OS that a user agent names, e.g. "CPU iPhone OS 18_5 like Mac OS X" -> "18.5". A desktop
// "Mac OS X 10_15_7" has no digit right after "OS ", so it gives null.
const OS_VERSION_PATTERN = /\bOS (\d+(?:_\d+)*)\b/

// The OS version part of a user agent (digits and dots only), or null when it names none.
export function osVersionOf(userAgent) {
  const match = OS_VERSION_PATTERN.exec(userAgent ?? '')
  return match ? match[1].replaceAll('_', '.') : null
}

// Starts watching. `describeNode(element)` gives the short name of an element for the record. Returns a function
// that stops watching.
export function watchLeaveClues({ doc, win, history, describeNode }) {
  const onPointer = (event) => {
    const target = event.target?.nodeType === 1 ? (event.target.closest(TAPPED_PART_SELECTOR) ?? event.target) : null
    history.noteLastPointer(event.type, describeNode(target))
  }
  const onBeforeInput = (event) => history.noteLastInput(event.inputType)

  const viewport = win.visualViewport
  let viewportHeight = viewport ? Math.round(viewport.height) : null
  const onViewportResize = () => {
    const nextHeight = Math.round(viewport.height)
    history.noteViewportResize(viewportHeight, nextHeight)
    viewportHeight = nextHeight
  }

  // A blur or focus of an element does not bubble, so only the window's own reaches these (not set to capture).
  const onWindowBlur = () => history.noteScreenEvent('window-blur')
  const onWindowFocus = () => history.noteScreenEvent('window-focus')
  const onVisibilityChange = () => history.noteScreenEvent(doc.visibilityState === 'hidden' ? 'page-hidden' : 'page-shown')
  const onPageHide = () => history.noteScreenEvent('pagehide')
  const onPageShow = () => history.noteScreenEvent('pageshow')
  const onFreeze = () => history.noteScreenEvent('page-frozen')
  const onResume = () => history.noteScreenEvent('page-resumed')

  const listenerOptions = { capture: true, passive: true }
  for (const type of POINTER_EVENT_TYPES) doc.addEventListener(type, onPointer, listenerOptions)
  doc.addEventListener('beforeinput', onBeforeInput, listenerOptions)
  viewport?.addEventListener('resize', onViewportResize)
  win.addEventListener('blur', onWindowBlur)
  win.addEventListener('focus', onWindowFocus)
  doc.addEventListener('visibilitychange', onVisibilityChange)
  win.addEventListener('pagehide', onPageHide)
  win.addEventListener('pageshow', onPageShow)
  doc.addEventListener('freeze', onFreeze)
  doc.addEventListener('resume', onResume)
  return () => {
    for (const type of POINTER_EVENT_TYPES) doc.removeEventListener(type, onPointer, listenerOptions)
    doc.removeEventListener('beforeinput', onBeforeInput, listenerOptions)
    viewport?.removeEventListener('resize', onViewportResize)
    win.removeEventListener('blur', onWindowBlur)
    win.removeEventListener('focus', onWindowFocus)
    doc.removeEventListener('visibilitychange', onVisibilityChange)
    win.removeEventListener('pagehide', onPageHide)
    win.removeEventListener('pageshow', onPageShow)
    doc.removeEventListener('freeze', onFreeze)
    doc.removeEventListener('resume', onResume)
  }
}
