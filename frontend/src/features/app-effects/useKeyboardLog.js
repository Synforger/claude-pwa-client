// Records which field brings the keyboard up, and whether a Japanese conversion started in it, into the backend's
// record (`sw-log`). Used by AppEffects to catch, on a real phone, the moment the suggestion bar stops appearing:
// the line says which field held the focus, with which attributes, in which container.
//
//   keyboard:focus          a field that takes text got the focus (one line, skipped for a repeat on the same field)
//   keyboard:composition    the focus left it: how many conversions started in it, when the first one did, how many
//                           were committed in kana only or converted, and whether one was still open; and, under
//                           `leave`, how it left (focusout, a focusin with no focusout, the page hiding), where the
//                           focus went, the state of the field in that instant, and the screen events of the two
//                           seconds before (a tab change, the field disabled or taken out of the page, a script
//                           that took the focus off). Also under `leave`: the last finger event and its element, the
//                           last `beforeinput`, the last change of the viewport's height, the field's state as the
//                           browser sees it (`:disabled`, an `[inert]` ancestor), the time stamp of the event that told
//                           the leave and whether the user caused it, and the OS version (leaveClues.js)
//   keyboard:left-settled   a short while after a conversion was left open: what holds the focus by then, whether the
//                           field is still in the page, and the screen events since (the focus coming back included)
//   keyboard:no-conversion  conversions were first committed in kana only, one after another (once in a run)
//
// The last two also carry what happened to the page since it started (keyboardHistory.js).
// WebKit leaves a conversion open when the focus leaves the field (a tap on Send does that), and no `compositionend`
// follows if the text is then replaced, so such a conversion is counted by the text it showed as the focus left.
// What the user types is never sent or kept: the text of a conversion is only looked at to tell its scripts,
// and what is sent is the field's attributes and sizes, counts, seconds and booleans.
import { useEffect } from 'react'
import { containerOf } from '../../_common/appUpdate.js'
import { chatTransport } from '../../transport/select.ts'
import { parseRollover } from '../chat/agentMessage.js'
import { getSnapshot, subscribe } from '../../state/sessions.js'
import { commitKindOf, keyboardHistory, tenthsOfSeconds } from './keyboardHistory.js'
import { osVersionOf, watchLeaveClues } from './leaveClues.js'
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
// How long after a conversion was left open the focus is looked at again: past the taps and the redraw that follow.
const SETTLE_DELAY_MS = 250
// A focus that comes back on the field this soon after it left is told as the focus coming back; a `focus()` call on it
// this soon is told as a script that gave it back.
const REGAIN_WINDOW_MS = 250
// A place in the code kept for a script that took the focus: this many frames, this long at most.
const CALLER_FRAME_COUNT = 2
const CALLER_MAX_LENGTH = 160
const ELEMENT_NODE = 1

// `value` in milliseconds, rounded to a tenth.
function roundedTenths(value) {
  return Math.round(value * 10) / 10
}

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

// Short name of a node of the page (an ancestor that was taken out, one that hides the field), or null.
function describeNode(node) {
  return node?.nodeType === ELEMENT_NODE ? { tag: node.tagName.toLowerCase(), name: nameOf(node) } : null
}

// What the record keeps of the element that the focus went to (or that holds it now), or null for none.
function describeTarget(node) {
  return node?.nodeType === ELEMENT_NODE ? describeField(node) : null
}

// The nearest element from `field` up that is not drawn (`display: none`), or null.
function hiddenAncestorOf(field, win) {
  for (let node = field; node?.nodeType === ELEMENT_NODE; node = node.parentElement) {
    if (win.getComputedStyle(node).display === 'none') return describeNode(node)
  }
  return null
}

// The state of `field` in the instant the focus leaves it.
export function describeFieldState(field, { doc, win }) {
  return {
    disabled: !!field.disabled,
    // `disabled` above is the field's own attribute; a `<fieldset disabled>` or an `[inert]` part around it takes the
    // focus off too, and only these two tell it.
    matchesDisabled: field.matches(':disabled'),
    inertAncestor: !!field.closest('[inert]'),
    readonly: !!field.readOnly,
    isConnected: field.isConnected,
    hasOffsetParent: field.offsetParent !== null,
    hiddenBy: hiddenAncestorOf(field, win),
    visibility: doc.visibilityState,
    documentHasFocus: doc.hasFocus(),
  }
}

// What the page does to the focus from a script is told apart from the user's taps by the place in the code that
// called `blur()` or `focus()`: the frames above this helper and the wrapper that called it, without the host.
function callerOf() {
  const lines = (new Error().stack ?? '').split('\n')
  const frames = lines[0].startsWith('Error') ? lines.slice(1) : lines
  return frames
    .slice(2, 2 + CALLER_FRAME_COUNT)
    .map(frame => frame.trim().replace(/^at\s+/, '').replace(/https?:\/\/[^/\s)]+/g, ''))
    .join(' < ')
    .slice(0, CALLER_MAX_LENGTH)
}

// Makes the `blur()` of the field that holds the focus, and the `focus()` of any other element, leave a screen event
// in `history` while `getFocusedField()` names a field, and the `focus()` of the field that was just left too (when
// `getJustLeftField()` names it). Returns a function that puts the page's own methods back.
function watchFocusCalls({ win, history, getFocusedField, getJustLeftField }) {
  const proto = win.HTMLElement?.prototype
  if (!proto) return () => {}
  const { blur, focus } = proto
  const wrappedBlur = function blurWrapper(...args) {
    if (getFocusedField() && this === getFocusedField()) history.noteScreenEvent('script-blur', callerOf())
    return blur.apply(this, args)
  }
  const wrappedFocus = function focusWrapper(...args) {
    if (getFocusedField() && this !== getFocusedField()) history.noteScreenEvent('script-focus-elsewhere', callerOf())
    if (this === getJustLeftField()) history.noteScreenEvent('script-focus-same-field', callerOf())
    return focus.apply(this, args)
  }
  proto.blur = wrappedBlur
  proto.focus = wrappedFocus
  return () => {
    if (proto.blur === wrappedBlur) proto.blur = blur
    if (proto.focus === wrappedFocus) proto.focus = focus
  }
}

// Watches the document's focus, composition and visibility events and writes the lines through `send`.
// Returns a function that stops watching. `now` is the clock in milliseconds (injected for tests), and `history`
// keeps the counts of this run of the page. `sessions` tells which tab is on the screen, and `schedule(fn, ms)` runs
// `fn` later and returns a function that cancels it (both injected for tests).
export function watchKeyboard({
  doc = document, win = window, send = sendSwLog, now = () => Date.now(), history = keyboardHistory,
  sessions = { subscribe, activeId: () => getSnapshot().activeId },
  schedule = (fn, delayMs) => {
    const id = win.setTimeout(fn, delayMs)
    return () => win.clearTimeout(id)
  },
} = {}) {
  // { field, at, wroteFocusLine, compositionCount, firstCompositionAt, commitCounts, observer, detached }
  let focused = null
  let leaveCount = 0
  const pendingSettles = new Set()
  let lastFocus = { field: null, at: -Infinity }
  // The field the focus left last, when, and the time stamp of the event that left it (null when it had none).
  let lastLeft = { field: null, at: -Infinity, stampMs: null }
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

  // Looks, while `focused.field` holds the focus, for the field being disabled and for it or an ancestor being taken
  // out of the page (WebKit sends no `focusout` for that), and leaves each as a screen event.
  const observeField = (field) => {
    if (typeof win.MutationObserver !== 'function') return null
    const state = { observer: null, detached: null }
    state.observer = new win.MutationObserver((records) => {
      for (const record of records) {
        if (record.type === 'attributes') {
          history.noteScreenEvent(field.disabled ? 'input-disabled' : 'input-enabled')
        }
      }
      if (state.detached || field.isConnected) return
      const removedRoot = records.flatMap(record => [...record.removedNodes]).find(node => node.contains(field))
      state.detached = { at: now(), removedRoot: describeNode(removedRoot) }
      history.noteScreenEvent('input-detached')
    })
    state.observer.observe(doc, { childList: true, subtree: true })
    state.observer.observe(field, { attributes: true, attributeFilter: ['disabled'] })
    return state
  }

  // A short while after a conversion was left open, says what holds the focus and whether the field is still there.
  const settleLater = (field, leaveId) => {
    const cancel = schedule(() => {
      pendingSettles.delete(cancel)
      const active = doc.activeElement
      send({
        stage: 'keyboard:left-settled',
        leaveId,
        name: nameOf(field),
        activeElement: describeTarget(active),
        fieldHoldsFocus: active === field,
        fieldIsConnected: field.isConnected,
        vvHeight: win.visualViewport ? Math.round(win.visualViewport.height) : null,
        recentScreenEvents: history.recentScreenEvents(),
      })
    }, SETTLE_DELAY_MS)
    pendingSettles.add(cancel)
  }

  // Ends the focus on the field: `via` is how it ended ('focusout', 'focusin' with no focusout before it, 'pagehide')
  // and `next` the element that the focus went to, when it is known. `event` is the event that told it, when there is one.
  const finish = (via, next = null, event = null) => {
    if (!focused) return
    const { field, at, wroteFocusLine, compositionCount, firstCompositionAt, commitCounts, observed } = focused
    const leftComposing = conversion?.field === field
    if (leftComposing && !conversion.wasCounted) {
      conversion.wasCounted = true
      countCommit(field, conversion.text)
    }
    focused = null
    lastLeft = { field, at: now(), stampMs: event?.timeStamp ?? null }
    observed?.observer.disconnect()
    if (!wroteFocusLine && compositionCount === 0) return
    leaveCount += 1
    send({
      stage: 'keyboard:composition',
      leaveId: leaveCount,
      name: nameOf(field),
      compositions: compositionCount,
      kanaOnlyCommits: commitCounts.kanaOnly,
      convertedCommits: commitCounts.converted,
      leftComposing,
      firstAfterSec: firstCompositionAt === null ? null : tenthsOfSeconds(firstCompositionAt - at),
      focusSec: tenthsOfSeconds(now() - at),
      leave: {
        via,
        to: describeTarget(next),
        // null when the focus has not gone anywhere that is known (a focusout with no related target, the page hiding)
        toIsSameElement: next ? next === field : null,
        ...describeFieldState(field, { doc, win }),
        detachedAgoSec: observed?.detached ? tenthsOfSeconds(now() - observed.detached.at) : null,
        removedRoot: observed?.detached?.removedRoot ?? null,
        // The event's own clock (milliseconds, in tenths) and whether the user's action made it, for ordering a
        // focusout against a focusin that follows in the same millisecond.
        eventStampMs: event ? roundedTenths(event.timeStamp) : null,
        eventIsTrusted: event ? event.isTrusted : null,
        osVersion: osVersionOf(win.navigator?.userAgent),
        ...history.leaveClues(),
      },
      recentScreenEvents: history.recentScreenEvents(),
      ...history.snapshot(),
    })
    if (leftComposing) settleLater(field, leaveCount)
  }

  // The focus coming back on the field it just left: how long after, by the events' own clock when both have one.
  const noteFocusComingBack = (field, event) => {
    if (lastLeft.field !== field || now() - lastLeft.at > REGAIN_WINDOW_MS) return
    const afterMs = lastLeft.stampMs === null ? now() - lastLeft.at : event.timeStamp - lastLeft.stampMs
    history.noteScreenEvent('focus-regained', `afterMs=${roundedTenths(afterMs)}`)
  }

  const onFocusIn = (event) => {
    const field = fieldOf(event.target)
    if (field) noteFocusComingBack(field, event)
    // A focus on an element while the last field never sent `focusout`: the field was taken out of the page, or the
    // focus came back to it without having left.
    finish('focusin', event.target, event)
    if (!field) return
    if (field.classList.contains(TERMINAL_FIELD_CLASS)) history.noteTerminalFocus()
    const at = now()
    const isRepeat = lastFocus.field === field && at - lastFocus.at < REPEAT_FOCUS_WINDOW_MS
    lastFocus = { field, at }
    focused = {
      field, at, wroteFocusLine: !isRepeat, compositionCount: 0, firstCompositionAt: null,
      commitCounts: { kanaOnly: 0, converted: 0 }, observed: observeField(field),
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
    if (focused && event.target === focused.field) finish('focusout', event.relatedTarget, event)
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
    finish('pagehide')
    history.noteHidden()
  }

  const onPageShow = (event) => {
    if (event.persisted) history.notePersistedPageShow()
    history.noteShown()
  }

  // The tab on the screen changing (or the list of tabs emptying) is told as a screen event.
  let shownTabId = sessions.activeId()
  const stopWatchingTabs = sessions.subscribe(() => {
    const id = sessions.activeId()
    if (id === shownTabId) return
    shownTabId = id
    history.noteScreenEvent(id ? 'tab-changed' : 'tab-emptied')
  })
  const stopWatchingFocusCalls = watchFocusCalls({
    win, history,
    getFocusedField: () => focused?.field ?? null,
    getJustLeftField: () => (now() - lastLeft.at <= REGAIN_WINDOW_MS ? lastLeft.field : null),
  })

  // Started before the listeners below so that what happens in one event is on the screen's record before the leave.
  const stopWatchingClues = watchLeaveClues({ doc, win, history, describeNode })
  doc.addEventListener('focusin', onFocusIn, true)
  doc.addEventListener('focusout', onFocusOut, true)
  doc.addEventListener('compositionstart', onCompositionStart, true)
  doc.addEventListener('compositionupdate', onCompositionUpdate, true)
  doc.addEventListener('compositionend', onCompositionEnd, true)
  doc.addEventListener('visibilitychange', onVisibilityChange)
  win.addEventListener('pagehide', onPageHide)
  win.addEventListener('pageshow', onPageShow)
  return () => {
    stopWatchingTabs()
    stopWatchingFocusCalls()
    stopWatchingClues()
    focused?.observed?.observer.disconnect()
    for (const cancel of pendingSettles) cancel()
    pendingSettles.clear()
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
