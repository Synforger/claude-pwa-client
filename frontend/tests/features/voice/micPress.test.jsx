// @vitest-environment jsdom
//
// The microphone button and the speaker button: one test for each case of the table of what a press does
// (docs/reference/voice.md), and what the long press and an agent that only listens show.
import React from 'react'
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, act } from '@testing-library/react'

vi.mock('../../../src/transport/http.ts', () => ({ apiFetch: vi.fn() }))
vi.mock('../../../src/features/voice/audio.js', () => ({ unlockAudio: vi.fn(), playSound: vi.fn() }))
vi.mock('../../../src/features/voice/conversation.js', () => ({ openConversation: vi.fn() }))

const { apiFetch } = await import('../../../src/transport/http.ts')
const { openConversation } = await import('../../../src/features/voice/conversation.js')
const { default: VoiceButtons } = await import('../../../src/features/voice/VoiceButtons.jsx')
const voiceTalk = await import('../../../src/features/voice/voice.js')
const voiceInput = await import('../../../src/features/voice/voiceInput.js')
const voiceStore = await import('../../../src/state/voice.js')
const inputStore = await import('../../../src/state/voiceInput.js')
const { setSessions, setActiveId } = await import('../../../src/state/sessions.js')
const { setMicMode, getSnapshot: micModeOf } = await import('../../../src/state/micMode.js')
const { LONG_PRESS_MS } = await import('../../../src/features/voice/useHoldMenu.js')
const { tRaw } = await import('../../../src/i18n/t.js')

const CONVERSATION = { pause_ms: 700, wait_ms: 3000, unfinished_endings: ['、'], interrupt: true }
const SPEAKS = { enabled: true, speaks: true, marks: [], listen: true, turn: false, conversation: CONVERSATION }
// x and y speak and listen; ear only listens; plain has no voice
const INFO = { x: SPEAKS, y: SPEAKS, ear: { ...SPEAKS, speaks: false }, plain: { enabled: false, speaks: false, marks: [] } }
const ok = (body = {}) => ({ ok: true, status: 200, json: async () => body })
const settle = () => act(() => new Promise((resolve) => setTimeout(resolve, 0)))

let opened   // the conversation parts that were opened, in order: { deps, handle }
beforeEach(() => {
  localStorage.clear()
  setMicMode('conversation')
  voiceStore._resetForTest()
  voiceTalk._resetForTest()
  voiceInput._resetForTest()
  setSessions([{ id: 'x', title: '題 X' }, { id: 'y', title: '題 Y' }, { id: 'ear', title: '耳' }, { id: 'plain', title: '無し' }])
  setActiveId('x')
  apiFetch.mockReset()
  apiFetch.mockImplementation(async (path, opts) => (
    path.endsWith('/voice') && !opts?.method ? ok(INFO[path.split('/')[2]]) : ok()))
  opened = []
  openConversation.mockReset()
  openConversation.mockImplementation(async (deps) => {
    const handle = { close: vi.fn(async () => {}), finish: vi.fn(async () => {}) }
    opened.push({ deps, handle })
    return handle
  })
  globalThis.AudioContext = class { close() { return Promise.resolve() } }
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: async () => ({ getTracks: () => [{ stop: () => {} }] }) } })
})
afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals() })

async function screen(sid = 'x') {
  const view = render(<VoiceButtons sid={sid} />)
  await settle()
  return {
    view,
    mic: () => view.queryByTestId('chat-mic-button'),
    speaker: () => view.queryByTestId('chat-voice-button'),
    menu: () => view.queryByTestId('voice-mic-modes'),
    line: () => view.queryByTestId('voice-error')?.textContent || '',
    async go(to) { setActiveId(to); view.rerender(<VoiceButtons sid={to} />); await settle() },
    async press() { fireEvent.click(view.getByTestId('chat-mic-button')); await settle() },
    async pressSpeaker() { fireEvent.click(view.getByTestId('chat-voice-button')); await settle() },
    hold() {
      vi.useFakeTimers()
      const button = view.getByTestId('chat-mic-button')
      fireEvent.pointerDown(button)
      act(() => { vi.advanceTimersByTime(LONG_PRESS_MS) })
      vi.useRealTimers()
      fireEvent.pointerUp(button)
      fireEvent.click(button)   // the click of the finger that leaves
    },
    async choose(way) {
      this.hold()
      fireEvent.click(view.getByTestId(`voice-mic-mode-${way}`))
      await settle()
    },
  }
}

const voiceOf = () => voiceStore.getSnapshot()
const inputOf = () => inputStore.getSnapshot()
const talking = (sid) => !!voiceOf().on[sid] && !!voiceOf().phase[sid]
const claims = () => apiFetch.mock.calls.filter(([path, opts]) => path.endsWith('/voice/conversation') && opts?.method === 'POST')

describe('a press with nothing open', () => {
  it('starts a conversation in that tab when the conversation is the way', async () => {
    const s = await screen('y')
    await s.press()
    expect(talking('y')).toBe(true)
    expect(claims()).toHaveLength(1)
    expect(inputOf().phase).toBeNull()
  })

  it('starts the input-only listening when input only is the way: no conversation is taken', async () => {
    setMicMode('input')
    const s = await screen('y')
    await s.press()
    expect(inputOf().sid).toBe('y')
    expect(voiceOf().on.y).toBeUndefined()
    expect(claims()).toHaveLength(0)
    expect(s.mic().getAttribute('aria-pressed')).toBe('true')
  })
})

describe('a press while a conversation with the microphone open is held in X', () => {
  it('on the microphone of X closes its microphone, whichever way is picked', async () => {
    const s = await screen('x')
    await s.press()
    setMicMode('input')
    await s.press()
    expect(voiceOf().on.x).toBeUndefined()
    expect(voiceOf().phase.x).toBeUndefined()
    expect(inputOf().phase).toBeNull()
    expect(opened[0].handle.close).toHaveBeenCalled()
  })

  it('on the microphone of Y lights nothing and says in one line where the talk is, whichever way is picked', async () => {
    const s = await screen('x')
    await s.press()
    await s.go('y')
    for (const way of ['conversation', 'input']) {
      setMicMode(way)
      await s.press()
      expect(s.line()).toBe(tRaw('voice.talking_elsewhere', { title: '題 X' }))
      expect(s.speaker().className).not.toContain('failed')   // a notice is no failure of the voice
      expect(s.mic().getAttribute('aria-pressed')).toBe('false')
      expect(voiceOf().on.y).toBeUndefined()
      expect(inputOf().phase).toBeNull()
      expect(talking('x')).toBe(true)
    }
  })

  it('on the speaker of X turns the voice of the replies on and off, and the talk goes on', async () => {
    const s = await screen('x')
    await s.press()
    await s.pressSpeaker()
    expect(voiceOf().quiet.x).toBeUndefined()
    await s.pressSpeaker()
    expect(voiceOf().quiet.x).toBe(true)
    expect(talking('x')).toBe(true)
  })
})

describe('a press while X only reads its replies aloud (the microphone is closed)', () => {
  async function aloudInX() {
    const s = await screen('x')
    await s.pressSpeaker()
    return s
  }

  it('on the microphone of X or Y, input only, starts listening and X goes on reading aloud', async () => {
    setMicMode('input')
    for (const tab of ['x', 'y']) {
      const s = await aloudInX()
      await s.go(tab)
      await s.press()
      expect(inputOf().sid).toBe(tab)
      expect(voiceOf().on.x).toBe(true)
      expect(voiceOf().quiet.x).toBeUndefined()
      expect(voiceOf().phase.x).toBeUndefined()
      await s.press()
      cleanup()
      voiceStore._resetForTest()
      voiceTalk._resetForTest()
    }
  })

  it('on the microphone of Y, conversation, closes X and starts in Y', async () => {
    const s = await aloudInX()
    await s.go('y')
    await s.press()
    expect(voiceOf().on.x).toBeUndefined()
    expect(talking('y')).toBe(true)
  })
})

describe('a press while the input-only listening runs', () => {
  async function listening(sid = 'x') {
    setMicMode('input')
    const s = await screen(sid)
    await s.press()
    return s
  }

  it('on the microphone of any tab stops it, and every tab showed it lit', async () => {
    const s = await listening('x')
    for (const tab of ['y', 'ear', 'plain']) {
      await s.go(tab)
      expect(s.mic().getAttribute('aria-pressed')).toBe('true')
    }
    await s.press()
    expect(inputOf().phase).toBeNull()
    expect(opened[0].handle.finish).toHaveBeenCalledTimes(1)
    expect(s.mic()).toBeNull()   // a tab with no voice has no button once it is off
  })

  it('starts nothing new by a press while the last words are being written out', async () => {
    const s = await listening('x')
    let finished
    opened[0].handle.finish.mockImplementation(() => new Promise((resolve) => { finished = resolve }))
    await s.press()
    await s.press()
    expect(opened).toHaveLength(1)
    expect(inputOf().phase).toBe('hearing')
    await act(async () => { finished() })
    expect(inputOf().phase).toBeNull()
  })

  it('picking the conversation on Y stops it and starts a conversation in Y', async () => {
    const s = await listening('x')
    await s.go('y')
    await s.choose('conversation')
    expect(inputOf().phase).toBeNull()
    expect(opened[0].handle.finish).toHaveBeenCalledTimes(1)
    expect(talking('y')).toBe(true)
  })

  it('on the speaker of Y starts reading Y aloud, and the listening goes on', async () => {
    const s = await listening('x')
    await s.go('y')
    await s.pressSpeaker()
    expect(voiceOf().on.y).toBe(true)
    expect(voiceOf().phase.y).toBeUndefined()
    expect(inputOf().sid).toBe('x')
    expect(opened[0].handle.finish).not.toHaveBeenCalled()
  })
})

describe('the long press of the microphone', () => {
  it('shows the two ways above it, marks the one in use, and starts nothing by the release', async () => {
    const s = await screen('x')
    s.hold()
    await settle()
    expect(s.menu()).not.toBeNull()
    expect(s.view.getByTestId('voice-mic-mode-conversation').getAttribute('aria-checked')).toBe('true')
    expect(s.view.getByTestId('voice-mic-mode-input').getAttribute('aria-checked')).toBe('false')
    expect(voiceOf().on.x).toBeUndefined()
    expect(inputOf().phase).toBeNull()
  })

  it('closes on a press outside', async () => {
    const s = await screen('x')
    s.hold()
    fireEvent.pointerDown(document.body)
    expect(s.menu()).toBeNull()
  })

  it('starts the picked way, and a short press uses it from then on', async () => {
    const s = await screen('x')
    await s.choose('input')
    expect(s.menu()).toBeNull()
    expect(inputOf().sid).toBe('x')
    expect(micModeOf().mode).toBe('input')
    expect(localStorage.getItem('cpc_v1_mic_mode')).toBe('input')
    await s.press()
    await s.press()
    expect(inputOf().sid).toBe('x')
    expect(voiceOf().on.x).toBeUndefined()
  })
})

describe('an agent that only listens', () => {
  it('has no speaker button, types only on a press, offers no choice, and leaves the picked way as it was', async () => {
    const s = await screen('ear')
    expect(s.speaker()).toBeNull()
    s.hold()
    await settle()
    expect(s.menu()).toBeNull()
    expect(inputOf().sid).toBe('ear')   // the long press is an ordinary press there
    expect(voiceOf().on.ear).toBeUndefined()
    expect(claims()).toHaveLength(0)
    expect(micModeOf().mode).toBe('conversation')
  })

  it('gets no call from Siri', async () => {
    await voiceTalk.startCall('ear')
    expect(voiceOf().on.ear).toBeUndefined()
  })
})
