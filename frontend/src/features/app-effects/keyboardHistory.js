// What happened to the page since it started that may have left the keyboard without candidates: time spent in the
// background, text of a field replaced by the page (under the focus, or under an open conversion), tab switches
// under the focus, focus on the terminal's hidden field, rollovers of the tab on the screen, how conversions ended,
// and the times the page was left with one open. useKeyboardLog.js feeds the events in and adds the counts to its
// lines; ChatInput.jsx marks the places where it replaces the text of its field, and useCompositionClose.js the times
// the page was left. Nothing is sent from here, and no text is kept: only counts, seconds and booleans.
// It also keeps the last few seconds of what happened on the screen (the tab changed, the field was disabled or taken
// out of the page, a script took the focus off), so the line written as a field loses the focus can name them.

const MS_PER_TENTH_SECOND = 100
// A conversion committed in kana counts only from this many characters: a single one is often meant as it is.
const KANA_ONLY_MIN_LENGTH = 2
// This many kana-only commits in a row are taken as the keyboard offering no candidates.
const NO_CONVERSION_STREAK = 2
// The screen events that a line carries are the ones this long before it.
const RECENT_SCREEN_WINDOW_MS = 2_000
// Older events are dropped; this many are enough for a window of seconds.
const RECENT_SCREEN_MAX_COUNT = 20

const CONVERTED_CHARACTER = /[\p{Script=Han}\p{Script=Katakana}]/u
const HIRAGANA_CHARACTER = /\p{Script=Hiragana}/u
// Hiragana, punctuation, symbols, spaces and the long vowel mark (which belongs to neither kana script).
const KANA_ONLY_TEXT = /^[\p{Script=Hiragana}\p{P}\p{S}\sーｰ]+$/u

export function tenthsOfSeconds(ms) {
  return Math.round(ms / MS_PER_TENTH_SECOND) / 10
}

// How a conversion ended, told from the scripts in the committed text: 'converted' (it has kanji or katakana),
// 'kanaOnly' (hiragana and symbols only), or null when the text says neither.
export function commitKindOf(text) {
  if (!text) return null
  if (CONVERTED_CHARACTER.test(text)) return 'converted'
  const isKanaOnly = [...text].length >= KANA_ONLY_MIN_LENGTH
    && HIRAGANA_CHARACTER.test(text) && KANA_ONLY_TEXT.test(text)
  return isKanaOnly ? 'kanaOnly' : null
}

function holdsFocus(field) {
  return !!field && field.ownerDocument.activeElement === field
}

// The counts of one run of the page. `now` is the clock in milliseconds (injected for tests).
export function createKeyboardHistory({ now = () => Date.now() } = {}) {
  const startedAt = now()
  let hiddenAt = null
  let backgroundCount = 0
  let longestBackgroundMs = null
  let lastBackgroundMs = null
  let persistedPageShowCount = 0
  const replacedUnderFocus = { tabSwitch: 0, sendFailed: 0, send: 0 }
  let replacedWhileComposing = 0
  let tabSwitchesUnderFocus = 0
  let terminalFocusCount = 0
  let terminalFocusedAt = null
  const rolloverIds = new Set()
  let rolledOverAt = null
  let kanaOnlyStreak = 0
  let wasNoConversionSeen = false
  let hiddenWhileComposing = 0
  let closedOnHide = 0
  let screenEvents = []
  let lastPointer = null
  let lastInput = null
  let lastViewportResize = null

  // `{ ...fields, agoMs }` for the last note `entry` of a kind, or null when there is none.
  const withAgo = (entry) => {
    if (!entry) return null
    const { at, ...fields } = entry
    return { ...fields, agoMs: Math.round(now() - at) }
  }

  return {
    // The page went to the background. `visibilitychange` and `pagehide` both report it; it counts once.
    noteHidden() {
      if (hiddenAt !== null) return
      hiddenAt = now()
      backgroundCount += 1
    },

    // The page came back (`visibilitychange` or `pageshow`).
    noteShown() {
      if (hiddenAt === null) return
      lastBackgroundMs = now() - hiddenAt
      longestBackgroundMs = Math.max(longestBackgroundMs ?? 0, lastBackgroundMs)
      hiddenAt = null
    },

    // The browser restored the page from its back-forward cache (`pageshow` with `persisted`).
    notePersistedPageShow() {
      persistedPageShowCount += 1
    },

    // The page is about to put `nextText` into `field`. `cause` is a key of `replacedUnderFocus`, and `isComposing`
    // says that a conversion is still open in the field, which WebKit keeps open after the focus has left it.
    noteReplacedText(cause, field, nextText, isComposing) {
      if (!field || field.value === nextText) return
      if (isComposing) replacedWhileComposing += 1
      if (holdsFocus(field)) replacedUnderFocus[cause] += 1
    },

    // The tab changed while `field` was on the screen.
    noteTabSwitch(field) {
      if (holdsFocus(field)) tabSwitchesUnderFocus += 1
    },

    // The page went to the background while a conversion was open, with or without the focus on its field.
    noteHiddenWhileComposing() {
      hiddenWhileComposing += 1
    },

    // The page closed an open conversion as it went to the background.
    noteClosedOnHide() {
      closedOnHide += 1
    },

    // Something happened on the screen that may take the focus off a field. `kind` names it ('tab-changed',
    // 'tab-emptied', 'input-disabled', 'input-enabled', 'input-detached', 'script-blur', 'script-focus-elsewhere',
    // 'script-focus-same-field', 'focus-regained', and the window and page events of leaveClues.js) and `by` is where
    // it came from, when that is known (a short place in the code, never text of the user).
    noteScreenEvent(kind, by = null) {
      const event = { kind, at: now(), by }
      screenEvents = [...screenEvents, event].slice(-RECENT_SCREEN_MAX_COUNT)
    },

    // The screen events of the last few seconds, the oldest first, with how long ago each one was.
    recentScreenEvents() {
      const current = now()
      return screenEvents
        .filter(({ at }) => current - at <= RECENT_SCREEN_WINDOW_MS)
        .map(({ kind, at, by }) => ({ kind, agoSec: tenthsOfSeconds(current - at), by }))
    },

    // The last finger or pointer event of the page: its `type` and a short description of the element it came on.
    noteLastPointer(type, target) {
      lastPointer = { type, target, at: now() }
    },

    // The last `beforeinput` of the page: its `inputType` (a fixed word of the browser, never the text).
    noteLastInput(inputType) {
      lastInput = { inputType: inputType || null, at: now() }
    },

    // The visual viewport changed in height (the keyboard going up or down) from `fromHeight` to `toHeight`.
    noteViewportResize(fromHeight, toHeight) {
      lastViewportResize = { fromHeight, toHeight, at: now() }
    },

    // The last of each kind that is kept as one, with how long ago it was (null for one that never happened).
    leaveClues() {
      return {
        lastPointer: withAgo(lastPointer),
        lastInput: withAgo(lastInput),
        lastViewportResize: withAgo(lastViewportResize),
      }
    },

    noteTerminalFocus() {
      terminalFocusCount += 1
      terminalFocusedAt = now()
    },

    // A rollover restarted the conversation of the tab on the screen. `id` is its message's, so that a replay of the
    // stream counts it once.
    noteRollover(id) {
      if (rolloverIds.has(id)) return
      rolloverIds.add(id)
      rolledOverAt = now()
    },

    // A conversion ended as `kind` (see commitKindOf). Returns true the one time in a run when kana-only commits
    // first come in a row.
    noteCommit(kind) {
      if (kind === 'converted') kanaOnlyStreak = 0
      if (kind !== 'kanaOnly') return false
      kanaOnlyStreak += 1
      if (wasNoConversionSeen || kanaOnlyStreak < NO_CONVERSION_STREAK) return false
      wasNoConversionSeen = true
      return true
    },

    // The fields a line of the keyboard log carries. A duration of something that never happened is null.
    snapshot() {
      return {
        sinceBootSec: tenthsOfSeconds(now() - startedAt),
        backgroundCount,
        longestBackgroundSec: longestBackgroundMs === null ? null : tenthsOfSeconds(longestBackgroundMs),
        lastBackgroundSec: lastBackgroundMs === null ? null : tenthsOfSeconds(lastBackgroundMs),
        persistedPageShowCount,
        hiddenWhileComposing,
        closedOnHide,
        replacedUnderFocus: { ...replacedUnderFocus },
        replacedWhileComposing,
        tabSwitchesUnderFocus,
        terminalFocusCount,
        sinceTerminalFocusSec: terminalFocusedAt === null ? null : tenthsOfSeconds(now() - terminalFocusedAt),
        rolloverCount: rolloverIds.size,
        sinceRolloverSec: rolledOverAt === null ? null : tenthsOfSeconds(now() - rolledOverAt),
      }
    },
  }
}

// The history of this run of the page.
export const keyboardHistory = createKeyboardHistory()
