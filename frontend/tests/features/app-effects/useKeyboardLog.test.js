// @vitest-environment jsdom
//
// The keyboard log writes one `keyboard:focus` line when a field that takes text gets the focus and one
// `keyboard:composition` line when it leaves, so the record shows which field held the keyboard and whether a
// Japanese conversion started in it. It never keeps what is typed, and a field tapped again and again is thinned out.
// The line of a leave also names how the focus left, where it went, the state of the field and the screen events of the
// two seconds before, and what came just before it (the last finger event, the last input, the last change of the
// viewport's height, the window and page events); a conversion left open is looked at again a little later.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { watchKeyboard, watchRollovers, describeField } from '../../../src/features/app-effects/useKeyboardLog.js'
import { osVersionOf } from '../../../src/features/app-effects/leaveClues.js'
import { createKeyboardHistory } from '../../../src/features/app-effects/keyboardHistory.js'
import { ROLLOVER_OPENING } from '../../../src/features/chat/agentMessage.js'

let send
let clock
let stop
let tabId
let tabListeners
let scheduled

function start() {
  clock = 1_000
  send = vi.fn()
  tabId = 'tab-1'
  tabListeners = new Set()
  scheduled = []
  const now = () => clock
  const sessions = {
    subscribe: (listener) => { tabListeners.add(listener); return () => tabListeners.delete(listener) },
    activeId: () => tabId,
  }
  const schedule = (fn) => {
    const task = { fn, cancelled: false }
    scheduled.push(task)
    return () => { task.cancelled = true }
  }
  stop = watchKeyboard({
    doc: document, win: window, send, now, history: createKeyboardHistory({ now }), sessions, schedule,
  })
}

function showTab(id) {
  tabId = id
  for (const listener of tabListeners) listener()
}

// Runs what the watcher asked to run later, skipping what it cancelled.
function runScheduled() {
  for (const task of scheduled.splice(0)) if (!task.cancelled) task.fn()
}

// MutationObserver reports in a microtask.
const settleMutations = () => new Promise(resolve => setTimeout(resolve, 0))

function leaveTo(field, relatedTarget) {
  field.dispatchEvent(new FocusEvent('focusout', { bubbles: true, relatedTarget }))
}

function compose(field) {
  field.dispatchEvent(new CompositionEvent('compositionstart', { bubbles: true }))
}

function commit(field, data) {
  compose(field)
  field.dispatchEvent(new CompositionEvent('compositionend', { bubbles: true, data }))
}

function setVisibility(state) {
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(state)
  document.dispatchEvent(new Event('visibilitychange'))
}

function pageShow(persisted) {
  window.dispatchEvent(Object.assign(new Event('pageshow'), { persisted }))
}

function lines(stage) {
  return send.mock.calls.map(([line]) => line).filter(line => line.stage === stage)
}

function stages() {
  return send.mock.calls.map(([line]) => line.stage)
}

beforeEach(() => {
  document.body.innerHTML = `
    <textarea data-testid="chat-input" rows="2"></textarea>
    <input data-testid="terminal-input" autocorrect="off" autocomplete="off" spellcheck="false"
           autocapitalize="off" enterkeyhint="send" type="text" />
    <textarea class="xterm-helper-textarea extra" readonly inputmode="none"></textarea>
    <div contenteditable="true" id="editable"></div>
    <div class="inputarea" id="area"><textarea data-testid="boxed-input"></textarea></div>
    <iframe id="frame" class="extension-iframe"></iframe>
    <button id="button">Send</button>
    <input type="checkbox" id="check" />
  `
  start()
})

afterEach(() => {
  stop()
  document.body.innerHTML = ''
  vi.restoreAllMocks()
})

describe('watchKeyboard', () => {
  it('writes a focus line with the field, its attributes and the container, then a composition line on blur', () => {
    const field = document.querySelector('[data-testid=terminal-input]')
    field.focus()
    clock += 4_000
    field.blur()

    expect(stages()).toEqual(['keyboard:focus', 'keyboard:composition'])
    const [focus, composition] = send.mock.calls.map(([line]) => line)
    expect(focus).toMatchObject({
      tag: 'input',
      name: 'terminal-input',
      attributes: {
        autocorrect: 'off', autocomplete: 'off', spellcheck: 'false', autocapitalize: 'off',
        enterkeyhint: 'send', type: 'text', inputmode: null,
      },
      readonly: false,
      container: 'browser',
    })
    expect(focus).toHaveProperty('hasOffsetParent')
    expect(focus).toHaveProperty('width')
    expect(focus).toHaveProperty('height')
    expect(focus).toHaveProperty('vvHeight')
    expect(composition).toMatchObject({ name: 'terminal-input', compositions: 0, firstAfterSec: null, focusSec: 4 })
  })

  it('counts the conversions that start while a field holds the focus, and when the first one did', () => {
    const field = document.querySelector('[data-testid=chat-input]')
    field.focus()
    clock += 2_500
    compose(field)
    clock += 1_000
    compose(field)
    clock += 1_500
    field.blur()

    const composition = send.mock.calls[1][0]
    expect(composition).toMatchObject({ stage: 'keyboard:composition', compositions: 2, firstAfterSec: 2.5, focusSec: 5 })
  })

  it('names a field by its test id, else its first classes, else its tag', () => {
    expect(describeField(document.querySelector('[data-testid=chat-input]')).name).toBe('chat-input')
    expect(describeField(document.querySelector('.xterm-helper-textarea')).name).toBe('xterm-helper-textarea.extra')
    expect(describeField(document.querySelector('#editable')).name).toBe('div')
  })

  it('marks the hidden helper field of the terminal by its name and its read-only attribute', () => {
    const helper = document.querySelector('.xterm-helper-textarea')
    helper.focus()
    expect(send.mock.calls[0][0]).toMatchObject({
      name: 'xterm-helper-textarea.extra', readonly: true, attributes: { inputmode: 'none' },
    })
  })

  it('never keeps what the user typed', () => {
    const field = document.querySelector('[data-testid=chat-input]')
    field.focus()
    field.value = 'a secret sentence'
    compose(field)
    field.blur()
    expect(JSON.stringify(send.mock.calls)).not.toContain('secret')
  })

  it('thins a repeat focus on the same field out, but keeps the conversions that happened in it', () => {
    const field = document.querySelector('[data-testid=chat-input]')
    field.focus()
    field.blur()
    clock += 1_000
    field.focus()
    compose(field)
    field.blur()

    expect(stages()).toEqual(['keyboard:focus', 'keyboard:composition', 'keyboard:composition'])
    expect(send.mock.calls[2][0]).toMatchObject({ compositions: 1 })
  })

  it('writes the focus line again once the window has passed, and for another field at once', () => {
    const chat = document.querySelector('[data-testid=chat-input]')
    const terminal = document.querySelector('[data-testid=terminal-input]')
    chat.focus()
    terminal.focus()
    clock += 60_000
    chat.focus()
    expect(stages().filter(stage => stage === 'keyboard:focus')).toHaveLength(3)
  })

  it('stays silent for what raises no text keyboard', () => {
    document.querySelector('#button').focus()
    document.querySelector('#check').focus()
    document.querySelector('#button').blur()
    expect(send).not.toHaveBeenCalled()
  })

  it('writes the composition line of a field the page is hidden under (= pagehide)', () => {
    document.querySelector('[data-testid=chat-input]').focus()
    window.dispatchEvent(new Event('pagehide'))
    expect(stages()).toEqual(['keyboard:focus', 'keyboard:composition'])
  })

  it('counts commits in kana only apart from converted ones, and leaves out what says neither', () => {
    const field = document.querySelector('[data-testid=chat-input]')
    field.focus()
    for (const data of ['きょうは', 'らーめん。', '今日は', 'テスト', 'あ', '!?', 'ok です', '']) commit(field, data)
    field.blur()

    expect(lines('keyboard:composition')[0]).toMatchObject({ kanaOnlyCommits: 2, convertedCommits: 2 })
    expect(JSON.stringify(send.mock.calls)).not.toMatch(/きょう|らーめん|今日|テスト/)
  })

  it('says once in a run that commits in kana only came in a row', () => {
    const field = document.querySelector('[data-testid=chat-input]')
    field.focus()
    commit(field, 'きょう')
    commit(field, '天気')
    commit(field, 'いい')
    expect(lines('keyboard:no-conversion')).toHaveLength(0)
    clock += 3_000
    commit(field, 'ですね')
    commit(field, 'ほんと')

    expect(lines('keyboard:no-conversion')).toHaveLength(1)
    expect(lines('keyboard:no-conversion')[0]).toMatchObject({
      name: 'chat-input', sinceBootSec: 3, backgroundCount: 0, longestBackgroundSec: null, lastBackgroundSec: null,
      persistedPageShowCount: 0, replacedUnderFocus: { tabSwitch: 0, sendFailed: 0, send: 0 },
      tabSwitchesUnderFocus: 0, terminalFocusCount: 0, sinceTerminalFocusSec: null,
    })
  })

  it('counts a conversion left open as the focus goes by the text it showed, and only once', () => {
    const field = document.querySelector('[data-testid=chat-input]')
    field.focus()
    compose(field)
    field.dispatchEvent(new CompositionEvent('compositionupdate', { bubbles: true, data: 'きょう' }))
    field.blur()
    field.focus()
    field.dispatchEvent(new CompositionEvent('compositionend', { bubbles: true, data: 'きょう' }))
    commit(field, '今日')
    field.blur()

    expect(lines('keyboard:composition')).toMatchObject([
      { leftComposing: true, kanaOnlyCommits: 1, convertedCommits: 0 },
      { leftComposing: false, kanaOnlyCommits: 0, convertedCommits: 1 },
    ])
  })

  it('counts the stretches in the background once each, with the longest and the last', () => {
    setVisibility('hidden')
    window.dispatchEvent(new Event('pagehide'))
    clock += 90_000
    pageShow(true)
    setVisibility('visible')
    setVisibility('hidden')
    clock += 5_000
    setVisibility('visible')
    pageShow(false)
    const field = document.querySelector('[data-testid=chat-input]')
    field.focus()
    field.blur()

    expect(lines('keyboard:composition')[0]).toMatchObject({
      sinceBootSec: 95, backgroundCount: 2, longestBackgroundSec: 90, lastBackgroundSec: 5, persistedPageShowCount: 1,
    })
  })

  it('counts the focus on the hidden field of the terminal and how long ago the last one was', () => {
    const helper = document.querySelector('.xterm-helper-textarea')
    helper.focus()
    helper.blur()
    clock += 1_000
    helper.focus()
    clock += 7_000
    const field = document.querySelector('[data-testid=chat-input]')
    field.focus()
    field.blur()

    expect(lines('keyboard:composition').at(-1)).toMatchObject({ terminalFocusCount: 2, sinceTerminalFocusSec: 7 })
  })

  it('counts a rollover of the tab on the screen once, and how long ago it came', () => {
    const history = createKeyboardHistory({ now: () => clock })
    let deliver
    const transport = { subscribe: (handler) => { deliver = handler; return () => {} } }
    watchRollovers({ transport, shownSid: () => 'shown', history })
    const rollover = (sid, uuid, phase = 'start') => deliver({
      type: 'user_message', sid, uuid,
      text: `${ROLLOVER_OPENING}\n<session-rollover phase="${phase}">\ncarry on\n</session-rollover>`,
    })

    rollover('other', 'u1')
    rollover('shown', 'u2', 'close')
    deliver({ type: 'user_message', sid: 'shown', uuid: 'u3', text: 'hello' })
    expect(history.snapshot()).toMatchObject({ rolloverCount: 0, sinceRolloverSec: null })
    rollover('shown', 'u4')
    clock += 6_000
    rollover('shown', 'u4')
    expect(history.snapshot()).toMatchObject({ rolloverCount: 1, sinceRolloverSec: 6 })
  })

  describe('how the focus left', () => {
    function leftComposing(field) {
      field.focus()
      compose(field)
    }
    const compositionLine = () => lines('keyboard:composition').at(-1)

    it('names the element that the focus went to on a focusout, and says it is another element', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      leaveTo(field, document.querySelector('#button'))

      expect(compositionLine().leave).toMatchObject({
        via: 'focusout', to: { tag: 'button', name: 'button' }, toIsSameElement: false,
        disabled: false, readonly: false, isConnected: true, visibility: 'visible', hiddenBy: null,
        detachedAgoSec: null, removedRoot: null,
      })
      expect(typeof compositionLine().leave.documentHasFocus).toBe('boolean')
    })

    it('names an iframe that the focus went into', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      leaveTo(field, document.querySelector('#frame'))

      expect(compositionLine().leave).toMatchObject({ to: { tag: 'iframe', name: 'extension-iframe' } })
    })

    it('says the focus went nowhere known when a focusout has no related target', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      leaveTo(field, null)

      expect(compositionLine().leave).toMatchObject({ via: 'focusout', to: null, toIsSameElement: null })
    })

    it('says a field that was disabled under the focus is, and puts the change among the recent events', async () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      clock += 500
      field.disabled = true
      await settleMutations()
      clock += 300
      leaveTo(field, null)

      expect(compositionLine().leave).toMatchObject({ disabled: true })
      expect(compositionLine().recentScreenEvents).toEqual([{ kind: 'input-disabled', agoSec: 0.3, by: null }])
    })

    it('names the part that hides the field, by its class', () => {
      const field = document.querySelector('[data-testid=boxed-input]')
      leftComposing(field)
      document.querySelector('#area').style.display = 'none'
      leaveTo(field, null)

      expect(compositionLine().leave).toMatchObject({ hiddenBy: { tag: 'div', name: 'inputarea' } })
    })

    it('tells a field taken out of the page with its part, when a focusin on another field comes with no focusout', async () => {
      const field = document.querySelector('[data-testid=boxed-input]')
      leftComposing(field)
      clock += 2_000
      document.querySelector('#area').remove()
      await settleMutations()
      clock += 1_500
      const other = document.querySelector('[data-testid=chat-input]')
      other.focus()

      expect(compositionLine()).toMatchObject({ name: 'boxed-input', leftComposing: true })
      expect(compositionLine().leave).toMatchObject({
        via: 'focusin', isConnected: false, to: { name: 'chat-input' }, toIsSameElement: false,
        detachedAgoSec: 1.5, removedRoot: { tag: 'div', name: 'inputarea' },
      })
      // The test's own `focus()` call is a script that took the focus elsewhere.
      expect(compositionLine().recentScreenEvents.map(({ kind }) => kind)).toEqual([
        'input-detached', 'script-focus-elsewhere',
      ])
    })

    it('tells a focusin on the same element with no focusout apart from one on a new element', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      field.dispatchEvent(new FocusEvent('focusin', { bubbles: true }))

      expect(compositionLine().leave).toMatchObject({
        via: 'focusin', isConnected: true, to: { name: 'chat-input' }, toIsSameElement: true,
      })
    })

    it('puts a tab change and the tab list emptying among the recent events, and drops what is older than two seconds', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      showTab('tab-2')
      clock += 2_500
      showTab(null)
      clock += 500
      showTab(null)
      leaveTo(field, null)

      expect(compositionLine().recentScreenEvents).toEqual([{ kind: 'tab-emptied', agoSec: 0.5, by: null }])
    })

    it('names the place in the code that took the focus off the field, without the host of the page', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      field.blur()

      const [event] = compositionLine().recentScreenEvents
      expect(event.kind).toBe('script-blur')
      expect(event.by).toEqual(expect.any(String))
      expect(event.by).not.toMatch(/https?:\/\//)
    })

    it('names a script that put the focus on another element while the field held it', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      document.querySelector('[data-testid=terminal-input]').focus()

      expect(compositionLine().recentScreenEvents.map(({ kind }) => kind)).toEqual(['script-focus-elsewhere'])
    })

    it('puts the page\'s own blur and focus back when it stops', () => {
      const { blur, focus } = window.HTMLElement.prototype
      expect(blur.name).toBe('blurWrapper')
      stop()
      expect(window.HTMLElement.prototype.blur.name).toBe('blur')
      expect(window.HTMLElement.prototype.focus.name).toBe('focus')
      start()
      expect(focus.name).toBe('focusWrapper')
    })

    it('looks again a little later after a conversion was left open, and says what holds the focus then', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      const terminal = document.querySelector('[data-testid=terminal-input]')
      terminal.focus()
      expect(lines('keyboard:left-settled')).toHaveLength(0)
      runScheduled()

      expect(lines('keyboard:left-settled')).toMatchObject([{
        leaveId: compositionLine().leaveId, name: 'chat-input', activeElement: { name: 'terminal-input' },
        fieldHoldsFocus: false, fieldIsConnected: true,
      }])
    })

    it('says the field holds the focus again when it got it back by then', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      leaveTo(field, null)
      field.focus()
      runScheduled()

      expect(lines('keyboard:left-settled')[0]).toMatchObject({ fieldHoldsFocus: true })
    })

    it('does not look again after a leave with no conversion open, or once it stopped', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      field.focus()
      field.blur()
      runScheduled()
      leftComposing(field)
      field.blur()
      stop()
      runScheduled()

      expect(lines('keyboard:left-settled')).toHaveLength(0)
    })
  })

  describe('what came before the leave', () => {
    const IPHONE_AGENT = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148'
    const leave = () => lines('keyboard:composition').at(-1).leave
    const kinds = (events) => events.map(({ kind }) => kind)

    function leftComposing(field) {
      field.focus()
      compose(field)
    }

    function fakeVisualViewport(height) {
      const target = Object.assign(new EventTarget(), { height })
      Object.defineProperty(window, 'visualViewport', { configurable: true, value: target })
      return (nextHeight) => { target.height = nextHeight; target.dispatchEvent(new Event('resize')) }
    }

    afterEach(() => {
      delete window.visualViewport
    })

    it('names the last finger event and the part that was touched, and how long before it was', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      document.querySelector('#area').dispatchEvent(new Event('touchstart', { bubbles: true }))
      clock += 100
      document.querySelector('#button').dispatchEvent(new Event('touchend', { bubbles: true }))
      clock += 300
      leaveTo(field, null)

      expect(leave().lastPointer).toEqual({ type: 'touchend', target: { tag: 'button', name: 'button' }, agoMs: 300 })
    })

    it('says no finger event when there was none', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      leaveTo(field, null)

      expect(leave()).toMatchObject({ lastPointer: null, lastInput: null, lastViewportResize: null })
    })

    it('names the kind of the last input and how long before it was, and never the text of it', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      const input = (inputType, data) => field.dispatchEvent(
        new InputEvent('beforeinput', { bubbles: true, inputType, data }),
      )
      input('insertText', 'a')
      clock += 40
      input('insertCompositionText', 'かな')
      clock += 250
      leaveTo(field, null)

      expect(leave().lastInput).toEqual({ inputType: 'insertCompositionText', agoMs: 250 })
      expect(JSON.stringify(send.mock.calls)).not.toContain('かな')
    })

    it('names the last change of the height of the visual viewport, from and to, and how long before it was', () => {
      stop()
      const resizeTo = fakeVisualViewport(812)
      start()
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      resizeTo(408)
      clock += 600
      resizeTo(812)
      clock += 200
      leaveTo(field, null)

      expect(leave().lastViewportResize).toEqual({ fromHeight: 408, toHeight: 812, agoMs: 200 })
    })

    it('puts the window and the page leaving and coming back among the recent events, and not the blur of a field', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      window.dispatchEvent(new Event('blur'))
      window.dispatchEvent(new Event('focus'))
      setVisibility('hidden')
      setVisibility('visible')
      pageShow(false)
      document.dispatchEvent(new Event('freeze'))
      document.dispatchEvent(new Event('resume'))
      // The page hiding is itself a leave, so it comes last.
      window.dispatchEvent(new Event('pagehide'))

      expect(lines('keyboard:composition').at(-1).leave.via).toBe('pagehide')
      expect(kinds(lines('keyboard:composition').at(-1).recentScreenEvents)).toEqual([
        'window-blur', 'window-focus', 'page-hidden', 'page-shown', 'pageshow', 'page-frozen', 'page-resumed',
        'pagehide',
      ])
    })

    it('does not take the blur of the field itself for the window losing the focus', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      field.blur()

      expect(kinds(lines('keyboard:composition').at(-1).recentScreenEvents)).toEqual(['script-blur'])
    })

    it('tells a field disabled by a fieldset or under an inert part from one that is disabled itself', () => {
      document.body.insertAdjacentHTML('beforeend', `
        <fieldset id="set"><textarea data-testid="in-set"></textarea></fieldset>
        <div id="shell"><textarea data-testid="in-shell"></textarea></div>`)
      const inSet = document.querySelector('[data-testid=in-set]')
      leftComposing(inSet)
      document.querySelector('#set').disabled = true
      leaveTo(inSet, null)
      expect(leave()).toMatchObject({ disabled: false, matchesDisabled: true, inertAncestor: false })

      const inShell = document.querySelector('[data-testid=in-shell]')
      leftComposing(inShell)
      document.querySelector('#shell').setAttribute('inert', '')
      leaveTo(inShell, null)
      expect(leave()).toMatchObject({ disabled: false, matchesDisabled: false, inertAncestor: true })
    })

    it('gives the time stamp of the event that left the field, and whether the user made it', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      leaveTo(field, null)

      expect(leave()).toMatchObject({ eventStampMs: expect.any(Number), eventIsTrusted: false })
    })

    it('gives the version of the OS and nothing else of the user agent', () => {
      vi.spyOn(window.navigator, 'userAgent', 'get').mockReturnValue(IPHONE_AGENT)
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      leaveTo(field, null)

      expect(leave().osVersion).toBe('18.5')
      expect(JSON.stringify(send.mock.calls)).not.toContain('Mobile/15E148')
    })

    it('reads the version of the OS from a user agent, and gives null when it names none', () => {
      expect(osVersionOf(IPHONE_AGENT)).toBe('18.5')
      expect(osVersionOf('Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X)')).toBe('26.0')
      expect(osVersionOf('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15')).toBeNull()
      expect(osVersionOf(undefined)).toBeNull()
    })

    it('tells a script that gave the focus back from the focus coming back by itself, in the settled line', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      clock += 10
      field.blur()
      field.focus()
      runScheduled()

      expect(kinds(lines('keyboard:left-settled')[0].recentScreenEvents)).toEqual([
        'script-blur', 'script-focus-same-field', 'focus-regained',
      ])
      const regained = lines('keyboard:left-settled')[0].recentScreenEvents.at(-1)
      expect(regained.by).toMatch(/^afterMs=\d/)
    })

    it('puts the focus coming back with no script call in the settled line, only when it comes back soon', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      leaveTo(field, null)
      field.dispatchEvent(new FocusEvent('focusin', { bubbles: true }))
      runScheduled()
      expect(kinds(lines('keyboard:left-settled')[0].recentScreenEvents)).toEqual(['focus-regained'])

      clock += 3_000
      compose(field)
      leaveTo(field, null)
      clock += 300
      field.dispatchEvent(new FocusEvent('focusin', { bubbles: true }))
      runScheduled()
      expect(kinds(lines('keyboard:left-settled')[1].recentScreenEvents)).not.toContain('focus-regained')
    })

    it('does not call a focusin with no focusout before it the focus coming back', () => {
      const field = document.querySelector('[data-testid=chat-input]')
      leftComposing(field)
      field.dispatchEvent(new FocusEvent('focusin', { bubbles: true }))
      runScheduled()

      expect(kinds(lines('keyboard:left-settled')[0].recentScreenEvents)).toEqual([])
    })
  })

  it('stops watching when told to', () => {
    stop()
    document.querySelector('[data-testid=chat-input]').focus()
    expect(send).not.toHaveBeenCalled()
  })
})
