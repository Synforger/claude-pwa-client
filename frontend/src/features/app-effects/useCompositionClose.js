// Closes a conversion (Japanese input) that is still open in the focused field when the page leaves the screen. Used
// by AppEffects, for every field of the page.
// A home screen web app that is left with a conversion open is reported to leave the keyboard of the app opened next
// without candidates (WebKit). The caret is moved and put back, which is meant to end the conversion, and the focus is
// taken off the field. With no conversion open nothing is touched, so the keyboard stays as the user left it. Only a
// home screen web app does it: elsewhere the fault is not reported, and taking the focus off would only cost the user
// (a name being edited is saved on blur), so the page is only counted there.
// How often the page was left that way, and how often it closed one, goes into the keyboard log (keyboardHistory.js).
import { useEffect } from 'react'
import { containerOf } from '../../_common/appUpdate.js'
import { keyboardHistory } from './keyboardHistory.js'

// Moves the caret of `field` away and back. A field with no caret to move (a number input, an editable element) is
// left as it is.
function moveCaretAndBack(field) {
  const { selectionStart, selectionEnd, selectionDirection } = field
  if (typeof selectionStart !== 'number') return
  const elsewhere = selectionStart === 0 && selectionEnd === 0 ? field.value.length : 0
  field.setSelectionRange(elsewhere, elsewhere)
  field.setSelectionRange(selectionStart, selectionEnd, selectionDirection)
}

// Watches the document's conversions and the page leaving the screen. Returns a function that stops watching.
// `history` keeps the counts of this run of the page; `isHomeScreen` says whether the page runs as a home screen web app.
export function watchCompositionClose({
  doc = document, win = window, history = keyboardHistory,
  isHomeScreen = () => containerOf(win) === 'home-screen',
} = {}) {
  // The field of the conversion under way. It is kept when the focus leaves the field, as WebKit keeps the conversion.
  let composingField = null
  // `visibilitychange` and `pagehide` both report that the page left; it is handled once.
  let hasLeft = false

  const leave = () => {
    if (hasLeft) return
    hasLeft = true
    const field = composingField
    if (!field?.isConnected) return
    history.noteHiddenWhileComposing()
    if (doc.activeElement !== field || !isHomeScreen()) return
    // Counted first, so that the line written as the focus goes carries it.
    history.noteClosedOnHide()
    composingField = null
    moveCaretAndBack(field)
    field.blur()
  }

  const comeBack = () => { hasLeft = false }

  const onCompositionStart = (event) => { composingField = event.target }
  const onCompositionEnd = () => { composingField = null }
  const onVisibilityChange = () => {
    if (doc.visibilityState === 'hidden') leave()
    else comeBack()
  }

  doc.addEventListener('compositionstart', onCompositionStart, true)
  doc.addEventListener('compositionend', onCompositionEnd, true)
  doc.addEventListener('visibilitychange', onVisibilityChange)
  win.addEventListener('pagehide', leave)
  win.addEventListener('pageshow', comeBack)
  return () => {
    doc.removeEventListener('compositionstart', onCompositionStart, true)
    doc.removeEventListener('compositionend', onCompositionEnd, true)
    doc.removeEventListener('visibilitychange', onVisibilityChange)
    win.removeEventListener('pagehide', leave)
    win.removeEventListener('pageshow', comeBack)
  }
}

export function useCompositionClose() {
  useEffect(() => watchCompositionClose(), [])
}
