// Records which field brings the keyboard up, and whether a Japanese conversion started in it, into the backend's
// record (`sw-log`). Used by AppEffects to catch, on a real phone, the moment the suggestion bar stops appearing:
// the line says which field held the focus, with which attributes, in which container.
//
//   keyboard:focus          a field that takes text got the focus (one line, skipped for a repeat on the same field)
//   keyboard:composition    the focus left it: how many conversions started in it, when the first one did, how many
//                           were committed in kana only or converted, and whether one was still open
//   keyboard:no-conversion  conversions were first committed in kana only, one after another (once in a run)
//
// The last two also carry what happened to the page since it started (keyboardHistory.js).
// WebKit leaves a conversion open when the focus leaves the field (a tap on Send does that), and no `compositionend`
// follows if the text is then replaced, so such a conversion is counted by the text it showed as the focus left.
// What the user types is never sent or kept: the text of a conversion is only looked at to tell its scripts,
// and what is sent is the field's attributes and sizes, counts, seconds and booleans.
import { useEffect } from 'react'
import { containerOf } from '../../_common/appUpdate.js'
import { getSnapshot } from '../../state/sessions.js'
import { chatTransport } from '../../transport/select.ts'
import { parseRollover } from '../chat/agentMessage.js'
import { commitKindOf, keyboardHistory, tenthsOfSeconds } from './keyboardHistory.js'
import { sendSwLog } from './swLog.js'

const FIELD_SELECTOR = 'input, textarea, [contenteditable=""], [contenteditable="true"]'
// Input types that never raise a text keyboard.
const NON_TEXT_INPUT_TYPES = new Set([
  'button', 'checkbox', 'color', 'file', 'image', 'radio', 'range', 'reset', 'submit',
])
const FIELD_ATTRIBUTES = [
  'autocorrect', 'autocomplete', 'spellcheck', 'autocapitalize', 'inputmode', 'enterkeyhint', 'type',
]
const NAME_MAX_LENGTH = 40
const NAME_CLASS_COUNT = 2
// The class of the hidden field through which the terminal (xterm.js) takes the keyboard.
const TERMINAL_FIELD_CLASS = 'xterm-helper-textarea'
// A focus on the same field within this long of the last one writes no `keyboard:focus` line, so a field that is
// tapped again and again does not swell the record.
const REPEAT_FOCUS_WINDOW_MS = 10_000

// The field that takes text and holds `target`, or null for a button, a checkbox and the like.
function fieldOf(target) {
  if (!target || typeof target.matches !== 'function' || !target.matches(FIELD_SELECTOR)) return null
  if (target.tagName === 'INPUT' && NON_TEXT_INPUT_TYPES.has((target.type || '').toLowerCase())) return null
  return target
}

// A short name that tells the fields apart in the record: the test id, else the first classes, else the tag.
function nameOf(field) {
  const testId = field.getAttribute('data-testid')
  const classes = typeof field.className === 'string' ? field.className.trim().split(/\s+/).filter(Boolean) : []
  const name = testId || classes.slice(0, NAME_CLASS_COUNT).join('.') || field.tagName.toLowerCase()
  return name.slice(0, NAME_MAX_LENGTH)
}

// What the record keeps of a field: attributes as written (null when absent), and whether it is on the screen.
export function describeField(field) {
  const attributes = {}
  for (const name of FIELD_ATTRIBUTES) attributes[name] = field.getAttribute(name)
  const rect = field.getBoundingClientRect()
  return {
    tag: field.tagName.toLowerCase(),
    name: nameOf(field),
    attributes,
    readonly: !!field.readOnly,
    hasOffsetParent: field.offsetParent !== null,
    width: Math.round(rect.width),
    height: Math.round(rect.height),
  }
}

// Watches the document's focus, composition and visibility events and writes the lines through `send`.
// Returns a function that stops watching. `now` is the clock in milliseconds (injected for tests), and `history`
// keeps the counts of this run of the page.
export function watchKeyboard({
  doc = document, win = window, send = sendSwLog, now = () => Date.now(), history = keyboardHistory,
} = {}) {
  let focused = null // { field, at, wroteFocusLine, compositionCount, firstCompositionAt, commitCounts }
  let lastFocus = { field: null, at: -Infinity }
  // The conversion under way, which can outlast the focus on its field: { field, text, wasCounted }
  let conversion = null

  // Counts a conversion of `field` that showed `text` as it was committed or left behind.
  const countCommit = (field, text) => {
    const kind = commitKindOf(text)
    if (!kind) return
    if (focused?.field === field) focused.commitCounts[kind] += 1
    if (history.noteCommit(kind)) {
      send({ stage: 'keyboard:no-conversion', name: nameOf(field), ...history.snapshot() })
    }
  }

  const finish = () => {
    if (!focused) return
    const { field, at, wroteFocusLine, compositionCount, firstCompositionAt, commitCounts } = focused
    const leftComposing = conversion?.field === field
    if (leftComposing && !conversion.wasCounted) {
      conversion.wasCounted = true
      countCommit(field, conversion.text)
    }
    focused = null
    if (!wroteFocusLine && compositionCount === 0) return
    send({
      stage: 'keyboard:composition',
      name: nameOf(field),
      compositions: compositionCount,
      kanaOnlyCommits: commitCounts.kanaOnly,
      convertedCommits: commitCounts.converted,
      leftComposing,
      firstAfterSec: firstCompositionAt === null ? null : tenthsOfSeconds(firstCompositionAt - at),
      focusSec: tenthsOfSeconds(now() - at),
      ...history.snapshot(),
    })
  }

  const onFocusIn = (event) => {
    finish()
    const field = fieldOf(event.target)
    if (!field) return
    if (field.classList.contains(TERMINAL_FIELD_CLASS)) history.noteTerminalFocus()
    const at = now()
    const isRepeat = lastFocus.field === field && at - lastFocus.at < REPEAT_FOCUS_WINDOW_MS
    lastFocus = { field, at }
    focused = {
      field, at, wroteFocusLine: !isRepeat, compositionCount: 0, firstCompositionAt: null,
      commitCounts: { kanaOnly: 0, converted: 0 },
    }
    if (isRepeat) return
    send({
      stage: 'keyboard:focus',
      ...describeField(field),
      container: containerOf(win),
      vvHeight: win.visualViewport ? Math.round(win.visualViewport.height) : null,
      innerHeight: win.innerHeight,
    })
  }

  const onFocusOut = (event) => {
    if (focused && event.target === focused.field) finish()
  }

  const onCompositionStart = (event) => {
    if (!focused || event.target !== focused.field) return
    conversion = { field: focused.field, text: '', wasCounted: false }
    focused.compositionCount += 1
    if (focused.firstCompositionAt === null) focused.firstCompositionAt = now()
  }

  const onCompositionUpdate = (event) => {
    if (conversion?.field === event.target) conversion.text = event.data
  }

  const onCompositionEnd = (event) => {
    const field = fieldOf(event.target)
    if (!field) return
    const wasCounted = conversion?.field === field && conversion.wasCounted
    conversion = null
    if (!wasCounted) countCommit(field, event.data)
  }

  const onVisibilityChange = () => {
    if (doc.visibilityState === 'hidden') history.noteHidden()
    else history.noteShown()
  }

  const onPageHide = () => {
    finish()
    history.noteHidden()
  }

  const onPageShow = (event) => {
    if (event.persisted) history.notePersistedPageShow()
    history.noteShown()
  }

  doc.addEventListener('focusin', onFocusIn, true)
  doc.addEventListener('focusout', onFocusOut, true)
  doc.addEventListener('compositionstart', onCompositionStart, true)
  doc.addEventListener('compositionupdate', onCompositionUpdate, true)
  doc.addEventListener('compositionend', onCompositionEnd, true)
  doc.addEventListener('visibilitychange', onVisibilityChange)
  win.addEventListener('pagehide', onPageHide)
  win.addEventListener('pageshow', onPageShow)
  return () => {
    doc.removeEventListener('focusin', onFocusIn, true)
    doc.removeEventListener('focusout', onFocusOut, true)
    doc.removeEventListener('compositionstart', onCompositionStart, true)
    doc.removeEventListener('compositionupdate', onCompositionUpdate, true)
    doc.removeEventListener('compositionend', onCompositionEnd, true)
    doc.removeEventListener('visibilitychange', onVisibilityChange)
    win.removeEventListener('pagehide', onPageHide)
    win.removeEventListener('pageshow', onPageShow)
  }
}

// Counts the rollovers that arrive on the chat stream for the tab on the screen. Returns a function that stops.
export function watchRollovers({
  transport = chatTransport, shownSid = () => getSnapshot().activeId, history = keyboardHistory,
} = {}) {
  return transport.subscribe((event) => {
    if (event.type !== 'user_message' || event.sid !== shownSid()) return
    if (parseRollover(event.text)?.phase === 'start') history.noteRollover(event.uuid)
  })
}

export function useKeyboardLog() {
  useEffect(() => watchKeyboard(), [])
  useEffect(() => watchRollovers(), [])
}
