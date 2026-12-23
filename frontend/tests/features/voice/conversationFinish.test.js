// The two ways a conversation closes: finish() writes out what was being said first, close() drops it.
import { describe, it, expect, vi } from 'vitest'

const vads = []
vi.mock('onnxruntime-web/wasm', () => ({ env: { wasm: {} } }))
vi.mock('@ricky0123/vad-web', () => ({
  MicVAD: {
    // a voice detector the test speaks into: pause() cuts a speech that is going on, as submitUserSpeechOnPause does
    new: async (options) => {
      const vad = {
        options,
        speaking: false,
        say() { vad.speaking = true; options.onSpeechStart() },
        start: vi.fn(async () => {}),
        pause: vi.fn(async () => {
          if (vad.speaking && options.submitUserSpeechOnPause) { vad.speaking = false; options.onSpeechEnd(new Float32Array([0.5])) }
        }),
        destroy: vi.fn(async () => {}),
      }
      vads.push(vad)
      return vad
    },
  },
}))

const { openConversation, PARTS_WAIT_MS } = await import('../../../src/features/voice/conversation.js')

async function opened({ onPiece } = {}) {
  const sent = []
  const handle = await openConversation({
    audioContext: {}, stream: Promise.resolve({}), turnModelUrl: null,
    settings: { pause_ms: 700, wait_ms: 3000, resume_ms: 400, unfinished_endings: ['、'], interrupt: true },
    fetchModel: async () => new ArrayBuffer(0),
    transcribe: async () => '言いかけの文、',
    send: (text) => sent.push(text),
    isSpeaking: () => false, subscribeSpeaking: () => () => {}, interrupt: () => {},
    onPiece, onPhase: () => {}, onError: () => {},
  })
  return { handle, sent, vad: vads.at(-1) }
}

describe('closing a conversation', () => {
  it('finish() sends the words being said when it was stopped, then closes', async () => {
    const { handle, sent, vad } = await opened()
    vad.say()
    await handle.finish()
    expect(sent).toEqual(['言いかけの文、'])
    expect(vad.destroy).toHaveBeenCalledTimes(1)
  })

  it('finish() with nothing said only closes', async () => {
    const { handle, sent, vad } = await opened()
    await handle.finish()
    expect(sent).toEqual([])
    expect(vad.destroy).toHaveBeenCalledTimes(1)
  })

  it('finish() ends when the parts never answer, standing on a stopped microphone', async () => {
    const { handle, vad } = await opened()
    vad.pause.mockImplementation(() => new Promise(() => {}))
    vad.destroy.mockImplementation(() => new Promise(() => {}))
    vi.useFakeTimers()
    let done = false
    handle.finish().then(() => { done = true })
    await vi.advanceTimersByTimeAsync(PARTS_WAIT_MS * 2)
    vi.useRealTimers()
    expect(done).toBe(true)
  })

  it('tells each piece of sound that arrives', async () => {
    const onPiece = vi.fn()
    const { vad } = await opened({ onPiece })
    const first = new Float32Array([0.1])
    const second = new Float32Array([0])
    vad.options.onFrameProcessed({}, first)
    vad.options.onFrameProcessed({}, second)
    expect(onPiece.mock.calls).toEqual([[first], [second]])
  })

  it('close() drops the words being said', async () => {
    const { handle, sent, vad } = await opened()
    vad.say()
    await handle.close()
    expect(sent).toEqual([])
    expect(vad.destroy).toHaveBeenCalledTimes(1)
  })
})
