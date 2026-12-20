// @vitest-environment jsdom
//
// A page left with a conversion open in the focused field moves the caret, puts it back and takes the focus off the
// field. With no conversion open, or with the focus elsewhere, no field is touched. The keyboard log counts both the
// times the page was left with a conversion open and the times one was closed.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { watchCompositionClose } from '../../../src/features/app-effects/useCompositionClose.js'
import { createKeyboardHistory } from '../../../src/features/app-effects/keyboardHistory.js'
import { watchKeyboard } from '../../../src/features/app-effects/useKeyboardLog.js'

let history
let send
let stops
let field

function compose(target) {
  target.dispatchEvent(new CompositionEvent('compositionstart', { bubbles: true }))
}

function commit(target) {
  target.dispatchEvent(new CompositionEvent('compositionend', { bubbles: true, data: '今日' }))
}

function setVisibility(state) {
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(state)
  document.dispatchEvent(new Event('visibilitychange'))
}

function counts() {
  const { hiddenWhileComposing, closedOnHide } = history.snapshot()
  return { hiddenWhileComposing, closedOnHide }
}

// A focused field with some text and the caret after its second character.
function focusWithText(target) {
  target.focus()
  target.value = 'きょうは'
  target.setSelectionRange(2, 2)
}

beforeEach(() => {
  document.body.innerHTML = `
    <textarea data-testid="chat-input"></textarea>
    <input data-testid="rename" type="text" />
    <input data-testid="number" type="number" />
  `
  field = document.querySelector('[data-testid=chat-input]')
  history = createKeyboardHistory()
  send = vi.fn()
  // In the order AppEffects mounts them.
  stops = [watchKeyboard({ send, history }), watchCompositionClose({ history, isHomeScreen: () => true })]
})

afterEach(() => {
  for (const stop of stops) stop()
  document.body.innerHTML = ''
  vi.restoreAllMocks()
})

describe('watchCompositionClose', () => {
  it('moves the caret and back and takes the focus off a field left with a conversion open', () => {
    focusWithText(field)
    compose(field)
    const select = vi.spyOn(field, 'setSelectionRange')
    setVisibility('hidden')

    expect(select.mock.calls.map(([start, end]) => [start, end])).toEqual([[0, 0], [2, 2]])
    expect(document.activeElement).toBe(document.body)
    expect(field.value).toBe('きょうは')
    expect(counts()).toEqual({ hiddenWhileComposing: 1, closedOnHide: 1 })
    const line = send.mock.calls.map(([sent]) => sent).find(sent => sent.stage === 'keyboard:composition')
    expect(line).toMatchObject({ backgroundCount: 1, hiddenWhileComposing: 1, closedOnHide: 1 })
  })

  it('does the same for any field, also one with no caret to move', () => {
    for (const name of ['rename', 'number']) {
      const target = document.querySelector(`[data-testid=${name}]`)
      target.focus()
      compose(target)
      window.dispatchEvent(new Event('pagehide'))
      expect(document.activeElement).toBe(document.body)
      window.dispatchEvent(new Event('pageshow'))
    }
    expect(counts()).toEqual({ hiddenWhileComposing: 2, closedOnHide: 2 })
  })

  it('leaves the focus and the caret alone with no conversion open', () => {
    focusWithText(field)
    const select = vi.spyOn(field, 'setSelectionRange')
    setVisibility('hidden')
    setVisibility('visible')
    compose(field)
    commit(field)
    setVisibility('hidden')
    window.dispatchEvent(new Event('pagehide'))

    expect(select).not.toHaveBeenCalled()
    expect(document.activeElement).toBe(field)
    expect(counts()).toEqual({ hiddenWhileComposing: 0, closedOnHide: 0 })
  })

  it('only counts a conversion left open in a field that no longer has the focus, once each time', () => {
    focusWithText(field)
    compose(field)
    field.blur()
    const other = document.querySelector('[data-testid=rename]')
    other.focus()
    setVisibility('hidden')
    window.dispatchEvent(new Event('pagehide'))

    expect(document.activeElement).toBe(other)
    expect(counts()).toEqual({ hiddenWhileComposing: 1, closedOnHide: 0 })
  })

  it('only counts outside a home screen web app, and leaves the focus and the caret alone', () => {
    for (const stop of stops) stop()
    stops = [watchKeyboard({ send, history }), watchCompositionClose({ history, isHomeScreen: () => false })]
    focusWithText(field)
    compose(field)
    window.dispatchEvent(new Event('pagehide'))
    expect(document.activeElement).toBe(field)
    expect(field.selectionStart).toBe(2)
    expect(counts()).toEqual({ hiddenWhileComposing: 1, closedOnHide: 0 })
  })

  it('stops watching when told to', () => {
    for (const stop of stops) stop()
    focusWithText(field)
    compose(field)
    setVisibility('hidden')
    expect(document.activeElement).toBe(field)
  })
})
