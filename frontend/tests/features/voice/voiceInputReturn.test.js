// @vitest-environment jsdom
//
// The input-only listening when the screen is seen again: one test or more for each row of the table of what happens
// then (docs/reference/voice.md). Sound is told apart only by whether its pieces arrive.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'

vi.mock('../../../src/transport/http.ts', () => ({ apiFetch: vi.fn() }))
vi.mock('../../../src/features/voice/audio.js', () => ({ unlockAudio: vi.fn(), playSound: vi.fn() }))
vi.mock('../../../src/features/voice/conversation.js', () => ({ openConversation: vi.fn() }))

const { apiFetch } = await import('../../../src/transport/http.ts')
const { openConversation } = await import('../../../src/features/voice/conversation.js')
const voiceInput = await import('../../../src/features/voice/voiceInput.js')
const { startVoiceInput, stopVoiceInput, isVoiceInputOn, LAST_WORDS_WAIT_MS, REOPEN_WAIT_MS } = voiceInput
const { PIECE_WAIT_MS } = await import('../../../src/features/voice/micReturn.js')
const { _resetForTest: resetTalk } = await import('../../../src/features/voice/voice.js')
const { getSnapshot: inputOf, subscribe: onInput } = await import('../../../src/state/voiceInput.js')
const { getSnapshot: spokenOf, takeSpoken } = await import('../../../src/state/spokenText.js')
const { setSessions, setActiveId } = await import('../../../src/state/sessions.js')
const { _resetForTest: resetVoice } = await import('../../../src/state/voice.js')
const { tRaw } = await import('../../../src/i18n/t.js')

const CONVERSATION = { pause_ms: 700, wait_ms: 3000, unfinished_endings: ['、'], interrupt: true }
const ok = (body = {}) => ({ ok: true, status: 200, json: async () => body })
const refusal = (status, code) => ({ ok: false, status, json: async () => ({ detail: { code } }) })
const never = () => new Promise(() => {})

let visibility
Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => visibility })

let opened       // the parts of detection that were opened: { deps, handle }
let streams      // the microphones that were opened: { track }
let contexts     // the sounds of the browser that were made
let nextMic      // what the next getUserMedia does (null: a running microphone)
let holding      // what the backend answers about the place of the listening screen
let flows        // the timers that deliver pieces of sound

function microphone() {
  const listeners = {}
  const track = {
    readyState: 'live', muted: false, stopped: false,
    stop() { track.stopped = true },
    addEventListener(name, run) { listeners[name] = run },
    end() { track.readyState = 'ended'; listeners.ended?.() },
  }
  const stream = { track, getTracks: () => [track] }
  streams.push(stream)
  return stream
}

beforeEach(() => {
  visibility = 'visible'
  resetVoice()
  resetTalk()
  voiceInput._resetForTest()
  for (const sid of Object.keys(spokenOf())) takeSpoken(sid)
  setSessions([{ id: 'a' }, { id: 'b' }])
  setActiveId('a')
  opened = []; streams = []; contexts = []; flows = []
  nextMic = null
  holding = async () => ok()
  apiFetch.mockReset()
  apiFetch.mockImplementation(async (path, opts) => {
    if (path.endsWith('/voice/transcription')) return ok({ text: '聞こえた文' })
    if (path.endsWith('/voice/input') && opts.jsonBody.resume) return holding()
    if (path.endsWith('/voice') && !opts?.method) return ok({ enabled: true, speaks: false, listen: true, turn: false, conversation: CONVERSATION })
    return ok()
  })
  openConversation.mockReset()
  openConversation.mockImplementation(async (deps) => {
    const handle = { close: vi.fn(async () => {}), finish: vi.fn(async () => {}) }
    opened.push({ deps, handle })
    return handle
  })
  globalThis.AudioContext = class {
    constructor() { this.state = 'running'; this.closed = false; contexts.push(this) }
    resume() { return Promise.resolve() }
    close() { this.closed = true; return Promise.resolve() }
  }
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: () => (nextMic ? nextMic() : Promise.resolve(microphone())) } })
})

afterEach(() => {
  voiceInput._resetForTest()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

// Start listening from the tab a, then hold the time still.
async function listening() {
  startVoiceInput('a')
  await vi.waitFor(() => expect(opened).toHaveLength(1))
  await new Promise((resolve) => setTimeout(resolve, 0))
  vi.useFakeTimers()
  return opened[0]
}

async function pass(ms) {
  for (let spent = 0; spent < ms; spent += 100) {
    await vi.advanceTimersByTimeAsync(100)
    await vi.dynamicImportSettled()
  }
}

// pieces of sound keep coming from the parts opened at `index`
function flow(index) {
  flows[index] = setInterval(() => opened[index]?.deps.onPiece(), 32)
}

function leave() {
  visibility = 'hidden'
  document.dispatchEvent(new Event('visibilitychange'))
}

// as transport/lifecycle.ts does it: its own event first, within the page event
function comeBack() {
  visibility = 'visible'
  window.dispatchEvent(new Event('cpc:fg'))
  document.dispatchEvent(new Event('visibilitychange'))
}

const records = () => apiFetch.mock.calls.filter(([path]) => path === '/log/sw').map(([, opts]) => opts.jsonBody)
const resumes = () => apiFetch.mock.calls.filter(([path, opts]) => path.endsWith('/voice/input') && opts.jsonBody.resume)
// long enough for a look, the reopening and the second wait for pieces
const WHOLE_LOOK_MS = PIECE_WAIT_MS * 2 + 500

describe('pieces of sound arrive', () => {
  it('nothing is done, however the flags of the track read', async () => {
    await listening()
    flow(0)
    leave()
    streams[0].track.muted = true
    streams[0].track.readyState = 'ended'
    contexts[0].state = 'interrupted'
    comeBack()
    await pass(WHOLE_LOOK_MS)
    expect(streams).toHaveLength(1)
    expect(streams[0].track.stopped).toBe(false)
    expect(opened[0].handle.finish).not.toHaveBeenCalled()
    expect(resumes()).toHaveLength(0)
    expect(isVoiceInputOn()).toBe(true)
    expect(inputOf().reason).toBeNull()
    expect(records()).toEqual([{
      stage: 'voice-input:return', trigger: 'foreground', readyState: 'ended', muted: true, audioContext: 'interrupted',
      reopened: false, result: 'arriving', ms: expect.any(Number),
    }])
  })
})

describe('no pieces arrive although the track reads live and not muted', () => {
  it('writes out what was heard, then opens the microphone and the sound again with the button lit all along', async () => {
    const first = await listening()
    const order = []
    first.handle.finish.mockImplementation(async () => {
      order.push('write')
      const text = await first.deps.transcribe(new Blob(['wav'], { type: 'audio/wav' }))
      first.deps.send(text)
    })
    holding = async () => { order.push('ask'); return ok() }
    const phases = []
    const stopWatching = onInput(() => phases.push(inputOf().phase))
    leave()
    comeBack()
    await pass(PIECE_WAIT_MS)
    await vi.waitFor(() => expect(opened).toHaveLength(2))
    flow(1)
    await pass(PIECE_WAIT_MS + 100)
    stopWatching()
    expect(order).toEqual(['write', 'ask'])
    expect(spokenOf()).toEqual({ a: ['聞こえた文'] })
    expect(resumes()).toHaveLength(1)
    expect(streams[0].track.stopped).toBe(true)
    expect(contexts[0].closed).toBe(true)
    expect(contexts).toHaveLength(2)
    expect(opened[1].deps.stream).not.toBe(first.deps.stream)
    expect(opened[1].deps.audioContext).toBe(contexts[1])
    expect(streams[1].track.stopped).toBe(false)
    expect(phases).not.toContain(null)
    expect(inputOf()).toMatchObject({ sid: 'a', reason: null })
    expect(records()).toEqual([expect.objectContaining({ readyState: 'live', muted: false, reopened: true, result: 'reopened' })])
  })

  it('counts a piece that was handed over right at the return as nothing', async () => {
    const first = await listening()
    leave()
    comeBack()
    first.deps.onPiece()
    await pass(PIECE_WAIT_MS)
    await vi.waitFor(() => expect(opened).toHaveLength(2))
  })

  it('goes on to open again when the earlier parts never finish closing', async () => {
    const first = await listening()
    first.handle.finish.mockImplementation(never)
    comeBack()
    await pass(PIECE_WAIT_MS + LAST_WORDS_WAIT_MS + 100)
    expect(opened).toHaveLength(2)
  })

  it('opens again even when it cannot ask whether it still listens', async () => {
    await listening()
    holding = async () => { throw new TypeError('Load failed') }
    comeBack()
    await pass(PIECE_WAIT_MS)
    await vi.waitFor(() => expect(opened).toHaveLength(2))
    expect(isVoiceInputOn()).toBe(true)
  })
})

describe('opening again does not work', () => {
  const stoppedWithTheLine = () => {
    expect(isVoiceInputOn()).toBe(false)
    expect(inputOf()).toMatchObject({ phase: null, reason: tRaw('voice.mic_stopped') })
    expect(streams.every((stream) => stream.track.stopped)).toBe(true)
  }

  it('no pieces from the new parts either: stops with the line', async () => {
    await listening()
    comeBack()
    await pass(WHOLE_LOOK_MS)
    expect(opened).toHaveLength(2)
    stoppedWithTheLine()
    expect(opened[1].handle.close).toHaveBeenCalled()
    expect(records()).toEqual([expect.objectContaining({ reopened: true, result: 'no-pieces' })])
  })

  it('the microphone is refused: stops with the line', async () => {
    await listening()
    nextMic = () => Promise.reject(Object.assign(new Error('denied'), { name: 'NotAllowedError' }))
    comeBack()
    await pass(PIECE_WAIT_MS + 100)
    stoppedWithTheLine()
    expect(records()).toEqual([expect.objectContaining({ result: 'refused', error: 'NotAllowedError' })])
  })

  it('the microphone never answers: stops with the line, and lets a late one go', async () => {
    await listening()
    let answer
    nextMic = () => new Promise((resolve) => { answer = resolve })
    comeBack()
    await pass(PIECE_WAIT_MS + REOPEN_WAIT_MS + 100)
    stoppedWithTheLine()
    const late = microphone()
    answer(late)
    await pass(200)
    expect(late.track.stopped).toBe(true)
    expect(opened).toHaveLength(1)
    expect(records()).toEqual([expect.objectContaining({ result: 'timed-out' })])
  })
})

describe('the person had turned the microphone off', () => {
  it('nothing is done', async () => {
    await listening()
    stopVoiceInput()
    await pass(200)
    leave()
    comeBack()
    await pass(WHOLE_LOOK_MS)
    expect(streams).toHaveLength(1)
    expect(records()).toEqual([])
    expect(inputOf().reason).toBeNull()
  })
})

describe('another screen started listening while this one was away', () => {
  it('does not open again: stops with the line of the other screen', async () => {
    await listening()
    holding = async () => refusal(409, 'voice_input_elsewhere')
    leave()
    comeBack()
    await pass(WHOLE_LOOK_MS)
    expect(streams).toHaveLength(1)
    expect(streams[0].track.stopped).toBe(true)
    expect(isVoiceInputOn()).toBe(false)
    expect(inputOf().reason).toBe(tRaw('voice.input_elsewhere'))
    expect(records()).toEqual([expect.objectContaining({ reopened: false, result: 'elsewhere' })])
  })
})

describe('the person presses the button while it opens again', () => {
  it('stops, and the microphone asked for does not stay open', async () => {
    await listening()
    let answer
    nextMic = () => new Promise((resolve) => { answer = resolve })
    comeBack()
    await pass(PIECE_WAIT_MS + 100)
    stopVoiceInput()
    await pass(100)
    expect(isVoiceInputOn()).toBe(false)
    const late = microphone()
    answer(late)
    await pass(200)
    expect(late.track.stopped).toBe(true)
    expect(opened).toHaveLength(1)
    expect(inputOf().reason).toBeNull()
  })

  it('stops, and the parts that open afterwards are closed', async () => {
    await listening()
    let answer
    openConversation.mockImplementation(() => new Promise((resolve) => { answer = resolve }))
    comeBack()
    await pass(PIECE_WAIT_MS + 100)
    stopVoiceInput()
    await pass(100)
    const handle = { close: vi.fn(async () => {}), finish: vi.fn(async () => {}) }
    answer(handle)
    await pass(200)
    expect(handle.close).toHaveBeenCalled()
    expect(streams[1].track.stopped).toBe(true)
    expect(isVoiceInputOn()).toBe(false)
  })

  it('adds the words said before even when they are still being written out', async () => {
    const first = await listening()
    let written
    first.handle.finish.mockImplementation(async () => {
      await new Promise((resolve) => { written = resolve })
      first.deps.send('戻る前の文')
    })
    comeBack()
    await pass(PIECE_WAIT_MS + 100)
    stopVoiceInput()
    written()
    await pass(200)
    expect(spokenOf()).toEqual({ a: ['戻る前の文'] })
    expect(isVoiceInputOn()).toBe(false)
  })
})

describe('when it looks', () => {
  it('when the track ends while the screen is seen, by the same table', async () => {
    await listening()
    streams[0].track.end()
    await pass(PIECE_WAIT_MS)
    await vi.waitFor(() => expect(opened).toHaveLength(2))
    flow(1)
    await pass(PIECE_WAIT_MS + 100)
    expect(records()).toEqual([expect.objectContaining({ trigger: 'track-ended', readyState: 'ended', result: 'reopened' })])
  })

  it('not when the track ends while the screen is away', async () => {
    await listening()
    leave()
    streams[0].track.end()
    await pass(WHOLE_LOOK_MS)
    expect(streams).toHaveLength(1)
    expect(records()).toEqual([])
  })

  it('once for the two events of one return', async () => {
    await listening()
    flow(0)
    leave()
    comeBack()
    await pass(WHOLE_LOOK_MS)
    expect(records()).toHaveLength(1)
  })

  it('tells nothing from a wait the screen was away during, and looks again for the return it passed over', async () => {
    await listening()
    comeBack()
    await pass(200)
    leave()
    comeBack()
    await pass(PIECE_WAIT_MS - 100)
    expect(streams).toHaveLength(1)
    expect(records()).toEqual([expect.objectContaining({ result: 'hidden' })])
    await pass(PIECE_WAIT_MS)
    await vi.waitFor(() => expect(opened).toHaveLength(2))
  })

  it('does not stop when the screen goes away while it opens again, and opens at the next return', async () => {
    await listening()
    comeBack()
    await pass(PIECE_WAIT_MS)
    await vi.waitFor(() => expect(opened).toHaveLength(2))
    leave()
    await pass(PIECE_WAIT_MS + 100)
    expect(isVoiceInputOn()).toBe(true)
    comeBack()
    await pass(PIECE_WAIT_MS)
    await vi.waitFor(() => expect(opened).toHaveLength(3))
    flow(2)
    await pass(PIECE_WAIT_MS + 100)
    expect(isVoiceInputOn()).toBe(true)
    expect(records().map((record) => record.result)).toEqual(['hidden', 'reopened'])
  })

  it('after the parts are open, when the screen comes back while they still load', async () => {
    let answer
    openConversation.mockImplementation((deps) => new Promise((resolve) => {
      answer = () => {
        const handle = { close: vi.fn(async () => {}), finish: vi.fn(async () => {}) }
        opened.push({ deps, handle })
        resolve(handle)
      }
    }))
    startVoiceInput('a')
    await vi.waitFor(() => expect(answer).toBeDefined())
    vi.useFakeTimers()
    comeBack()
    await pass(WHOLE_LOOK_MS)
    expect(streams).toHaveLength(1)
    expect(records()).toEqual([])
    answer()
    flow(0)
    await pass(PIECE_WAIT_MS + 100)
    expect(records()).toEqual([expect.objectContaining({ result: 'arriving' })])
  })
})
