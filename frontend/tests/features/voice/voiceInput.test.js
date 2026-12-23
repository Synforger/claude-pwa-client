// @vitest-environment jsdom
//
// The input-only listening: where the words go, how it stops, and what it leaves alone.
import { describe, it, expect, beforeEach, vi } from 'vitest'

vi.mock('../../../src/transport/http.ts', () => ({ apiFetch: vi.fn() }))
vi.mock('../../../src/features/voice/audio.js', () => ({ unlockAudio: vi.fn(), playSound: vi.fn() }))
vi.mock('../../../src/features/voice/conversation.js', () => ({ openConversation: vi.fn() }))

const { apiFetch } = await import('../../../src/transport/http.ts')
const { openConversation } = await import('../../../src/features/voice/conversation.js')
const { startVoiceInput, stopVoiceInput, isVoiceInputOn, NOTICE_MS, _resetForTest } = await import('../../../src/features/voice/voiceInput.js')
const { _resetForTest: resetTalk } = await import('../../../src/features/voice/voice.js')
const { getSnapshot: inputOf } = await import('../../../src/state/voiceInput.js')
const { getSnapshot: spokenOf, takeSpoken } = await import('../../../src/state/spokenText.js')
const { setSessions, setActiveId, removeSession } = await import('../../../src/state/sessions.js')
const { _resetForTest: resetVoice } = await import('../../../src/state/voice.js')
const { tRaw } = await import('../../../src/i18n/t.js')

const CONVERSATION = { pause_ms: 700, wait_ms: 3000, unfinished_endings: ['、'], interrupt: true }
const ok = (body = {}) => ({ ok: true, status: 200, json: async () => body })
const settle = () => new Promise((resolve) => setTimeout(resolve, 0))
const TABS = [{ id: 'a' }, { id: 'b' }, { id: 'api_c', kind: 'api' }]

let heard     // what the next transcription answers
let handle
let mic
beforeEach(() => {
  resetVoice()
  resetTalk()
  _resetForTest()
  for (const sid of Object.keys(spokenOf())) takeSpoken(sid)
  setSessions(TABS)
  setActiveId('a')
  heard = async () => ok({ text: ' 聞こえた文 ' })
  apiFetch.mockReset()
  apiFetch.mockImplementation(async (path, opts) => {
    if (path.endsWith('/voice/transcription')) return heard()
    if (path.endsWith('/voice') && !opts?.method) return ok({ enabled: true, speaks: false, listen: true, turn: false, conversation: CONVERSATION })
    return ok()
  })
  handle = { close: vi.fn(async () => {}), finish: vi.fn(async () => {}) }
  openConversation.mockReset()
  openConversation.mockImplementation(async () => handle)
  mic = { stopped: 0, refuse: null }
  globalThis.AudioContext = class { close() { return Promise.resolve() } }
  vi.stubGlobal('navigator', {
    mediaDevices: {
      getUserMedia: async () => {
        if (mic.refuse) throw Object.assign(new Error('Permission denied'), { name: mic.refuse })
        return { getTracks: () => [{ stop: () => { mic.stopped += 1 } }] }
      },
    },
  })
})

async function listening(sid = 'a') {
  startVoiceInput(sid)
  await settle()
  return openConversation.mock.calls.at(-1)[0]
}

// what conversation.js does once the person has finished speaking
async function say(deps) {
  const text = await deps.transcribe(new Blob(['wav'], { type: 'audio/wav' }))
  if (text) deps.send(text)
}

describe('where the words go', () => {
  it('to the tab on the screen when the speech ended, even when the screen moved before the words arrived', async () => {
    const deps = await listening('a')
    setActiveId('b')
    let answer
    heard = () => new Promise((resolve) => { answer = resolve })
    const said = say(deps)
    setActiveId('a')
    answer(ok({ text: '後で届く' }))
    await said
    expect(spokenOf()).toEqual({ b: ['後で届く'] })
  })

  it('to the tab it was started from when the tab on the screen has no input field', async () => {
    const deps = await listening('a')
    setActiveId('api_c')
    await say(deps)
    expect(spokenOf()).toEqual({ a: ['聞こえた文'] })
  })

  it('nowhere, with a line saying so, when that tab was closed before the words arrived', async () => {
    const deps = await listening('a')
    setActiveId('b')
    let answer
    heard = () => new Promise((resolve) => { answer = resolve })
    const said = say(deps)
    removeSession('b')
    answer(ok({ text: '行き場の無い文' }))
    await said
    expect(spokenOf()).toEqual({})
    expect(inputOf().reason).toBe(tRaw('voice.input_target_closed'))
    expect(isVoiceInputOn()).toBe(true)
  })
})

describe('what it leaves alone', () => {
  it('takes no hold of a conversation, stops no turn, and listens on while a reply plays', async () => {
    const deps = await listening('a')
    await say(deps)
    const [, sent] = apiFetch.mock.calls.find(([path]) => path === '/sessions/a/voice/transcription')
    expect(sent.headers).toEqual({ 'Content-Type': 'audio/wav', 'X-Voice-Input': expect.stringMatching(/^screen-/) })
    expect(apiFetch.mock.calls.some(([path]) => path.endsWith('/voice/conversation'))).toBe(false)
    expect(deps.stopTurn).toBeUndefined()
    expect(deps.isSpeaking()).toBe(false)
  })
})

describe('the end of stopping', () => {
  it('comes once the words still being written out are in the input field', async () => {
    const deps = await listening('a')
    let answer
    heard = () => new Promise((resolve) => { answer = resolve })
    handle.finish = vi.fn(() => say(deps))
    let ended = false
    const first = stopVoiceInput().then(() => { ended = true })
    const second = stopVoiceInput()   // asked again while it writes out: the same end
    await settle()
    expect(ended).toBe(false)
    answer(ok({ text: '最後の言葉' }))
    await Promise.all([first, second])
    expect(spokenOf()).toEqual({ a: ['最後の言葉'] })
    expect(isVoiceInputOn()).toBe(false)
  })

  it('comes at once when nothing is listening', async () => {
    await expect(stopVoiceInput()).resolves.toBeUndefined()
  })
})

// the requests about the place of the listening screen: [method, body]
const places = () => apiFetch.mock.calls
  .filter(([path]) => path.endsWith('/voice/input'))
  .map(([, opts]) => [opts.method, opts.jsonBody])
const elsewhere = async () => ({ ok: false, status: 409, json: async () => ({ detail: { code: 'voice_input_elsewhere' } }) })

describe('one screen listens at a time', () => {
  it('takes the place when started, before any sound, and names itself with the sound', async () => {
    const deps = await listening('a')
    await say(deps)
    const paths = apiFetch.mock.calls.map(([path]) => path)
    expect(paths.indexOf('/sessions/a/voice/input')).toBeLessThan(paths.indexOf('/sessions/a/voice/transcription'))
    const [[method, body]] = places()
    expect(method).toBe('POST')
    const [, sent] = apiFetch.mock.calls.find(([path]) => path === '/sessions/a/voice/transcription')
    expect(body).toEqual({ client: sent.headers['X-Voice-Input'] })
  })

  it('drops what was heard and stops with a line once another screen has taken the place', async () => {
    const deps = await listening('a')
    heard = elsewhere
    await say(deps)
    expect(spokenOf()).toEqual({})
    expect(isVoiceInputOn()).toBe(false)
    expect(inputOf().reason).toBe(tRaw('voice.input_elsewhere'))
    expect(handle.close).toHaveBeenCalled()
  })

  it('gives the place up when stopped, after the last words are written out', async () => {
    const deps = await listening('a')
    handle.finish.mockImplementation(async () => { await say(deps) })
    stopVoiceInput()
    await settle()
    const [method, body] = places().at(-1)
    expect(method).toBe('DELETE')
    expect(body).toEqual(places()[0][1])
    const paths = apiFetch.mock.calls.map(([path]) => path)
    expect(paths.lastIndexOf('/sessions/a/voice/input')).toBeGreaterThan(paths.lastIndexOf('/sessions/a/voice/transcription'))
  })

  it('keeps the place of a listening started again while the last words of the one before are written out', async () => {
    await listening('a')
    let finished
    handle.finish.mockImplementation(() => new Promise((resolve) => { finished = resolve }))
    stopVoiceInput()
    startVoiceInput('a')
    await settle()
    finished()
    await settle()
    expect(isVoiceInputOn()).toBe(true)
    expect(places().map(([method]) => method)).toEqual(['POST', 'POST'])
  })
})

describe('the stage it shows', () => {
  it('follows the listening, with the judging of the end shown as writing out', async () => {
    const deps = await listening('a')
    for (const [phase, shown] of [['listening', 'listening'], ['talking', 'talking'], ['judging', 'hearing'], ['hearing', 'hearing']]) {
      deps.onPhase(phase)
      expect(inputOf()).toMatchObject({ phase: shown, sid: 'a' })
    }
  })
})

describe('how it stops', () => {
  it('writes out what was being said, adds it, and lets the microphone go', async () => {
    const deps = await listening('a')
    let finished
    handle.finish.mockImplementation(async () => { await new Promise((resolve) => { finished = resolve }); await say(deps) })
    stopVoiceInput()
    await settle()
    expect(mic.stopped).toBe(1)
    expect(inputOf().phase).toBe('hearing')
    stopVoiceInput()   // a second stop while the last words are written out changes nothing
    finished()
    await settle()
    expect(handle.finish).toHaveBeenCalledTimes(1)
    expect(spokenOf().a).toEqual(['聞こえた文'])
    expect(isVoiceInputOn()).toBe(false)
    expect(handle.close).toHaveBeenCalled()
  })

  it('closes at once when stopped while the parts are still loading', async () => {
    startVoiceInput('a')
    stopVoiceInput()
    expect(isVoiceInputOn()).toBe(false)
    await settle()
    expect(openConversation).not.toHaveBeenCalled()
    expect(mic.stopped).toBe(1)
  })

  it('stops with a line when the tab it was started from is closed', async () => {
    await listening('a')
    removeSession('a')
    expect(isVoiceInputOn()).toBe(false)
    expect(inputOf().reason).toBe(tRaw('voice.input_tab_closed'))
    expect(handle.close).toHaveBeenCalled()
  })

  it('stops with the same line when the listening door says the tab is gone', async () => {
    const deps = await listening('a')
    heard = async () => ({ ok: false, status: 404, json: async () => ({ detail: { code: 'voice_unknown_session' } }) })
    await say(deps)
    expect(isVoiceInputOn()).toBe(false)
    expect(inputOf().reason).toBe(tRaw('voice.input_tab_closed'))
  })

  it('says why and stays off when the microphone is refused; the line goes away by itself', async () => {
    mic.refuse = 'NotAllowedError'
    vi.useFakeTimers()
    startVoiceInput('a')
    await vi.advanceTimersByTimeAsync(0)
    expect(isVoiceInputOn()).toBe(false)
    expect(inputOf().reason).toBe(tRaw('voice.mic_refused', { reason: 'Permission denied' }))
    await vi.advanceTimersByTimeAsync(NOTICE_MS)
    expect(inputOf().reason).toBeNull()
    vi.useRealTimers()
  })
})
