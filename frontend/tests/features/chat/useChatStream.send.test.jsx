// @vitest-environment jsdom
//
// Sends made one after another in a tab: a send made while an earlier one is still in flight (the backend waits up
// to 4 s to see the text in the conversation) is neither dropped nor sent ahead of it. Its bubble appears at once and
// its POST goes out once the earlier POST ended. Attachments an earlier send still carries are not sent twice.
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { useState } from 'react'
import { renderHook, act, waitFor } from '@testing-library/react'

const apiFetch = vi.fn()
vi.mock('../../../src/_common/api.js', () => ({ apiFetch: (...args) => apiFetch(...args) }))
vi.mock('../../../src/transport/http.ts', () => ({ apiFetch: (...args) => apiFetch(...args) }))
// no real waits between the tries of a send
vi.mock('../../../src/features/chat/postSend.js', async (importOriginal) => {
  const real = await importOriginal()
  return { ...real, postSend: (path, options, opts = {}) => real.postSend(path, options, { ...opts, waits: [0, 0] }) }
})
// the handler the chat gives the stream, so a test can hand it an event
const events = { emit: () => {} }
vi.mock('../../../src/transport/select.ts', () => ({
  chatTransport: {
    subscribe: (handler) => { events.emit = handler; return () => {} },
    setSubscribedSids: vi.fn(),
    setVoiceSids: vi.fn(),
    getOffset: () => null,
    getConfirmed: () => null,
    confirmHistory: vi.fn(),
    forgetConfirmed: vi.fn(),
    advanceOffset: vi.fn(),
    resetOffset: vi.fn(),
    bumpReconnect: vi.fn(),
    flushOffsets: vi.fn(),
  },
}))
vi.mock('../../../src/transport/connectionStatus.js', () => ({ useConnectionStatus: () => true }))
vi.mock('../../../src/features/voice/index.js', () => ({
  observeVoiceEvent: vi.fn(),
  subscribeVoice: () => () => {},
  voiceOnSids: () => '',
  voiceSpeakerSids: () => '',
  voiceMicSids: () => '',
}))

import { useChatStream } from '../../../src/features/chat/useChatStream.js'
import { isDraftVoice, unmarkDraftVoice } from '../../../src/state/draftVoice.js'

const SID = 'ses_a'

/** POSTs to the send doors that wait until the test answers them, in the order they were made. */
function holdSends() {
  const held = []
  apiFetch.mockImplementation((path, options) => {
    if (!path.startsWith(`/pty/${SID}/send`)) return Promise.resolve({ ok: true, json: async () => ({}) })
    return new Promise(resolve => {
      held.push({ path, options, answer: () => resolve({ ok: true, json: async () => ({ ok: true }) }) })
    })
  })
  return held
}

function mountTab(attachments = {}) {
  const clearAttachments = vi.fn()
  const view = renderHook(() => {
    const [messages, setMessages] = useState({ [SID]: [] })
    const [input, setInput] = useState({})
    const stream = useChatStream({
      activeSession: { id: SID },
      setMessages,
      input, setInput,
      attachments, clearAttachments,
      scrollToBottom: () => {}, isAtBottomRef: { current: true },
      sendStopIntent: () => {}, onSendFailed: () => {}, onStopUnavailable: () => {},
    })
    return { messages: messages[SID], sendMessage: stream.sendMessage, draft: input[SID] }
  })
  return { view, clearAttachments }
}

const userTexts = view => view.result.current.messages.filter(m => m.role === 'user').map(m => m.text)
const sentTexts = held => held.map(h => (h.options.body instanceof FormData ? h.options.body.get('text') : JSON.parse(h.options.body).text))

describe('sends made one after another', () => {
  beforeEach(() => { apiFetch.mockReset() })

  it('a send made while the earlier one is in flight is shown at once and sent after it', async () => {
    const held = holdSends()
    const { view } = mountTab()
    let first, second, third
    act(() => { first = view.result.current.sendMessage('なんか、三回くらい') })
    await waitFor(() => expect(held).toHaveLength(1))
    act(() => { second = view.result.current.sendMessage('つづけて') })
    act(() => { third = view.result.current.sendMessage('送ると今。') })
    expect(userTexts(view)).toEqual(['なんか、三回くらい', 'つづけて', '送ると今。'])
    expect(held).toHaveLength(1)                               // the later ones wait for the earlier POST

    await act(async () => { held[0].answer(); await first })
    await waitFor(() => expect(held).toHaveLength(2))
    expect(held).toHaveLength(2)
    await act(async () => { held[1].answer(); await second })
    await waitFor(() => expect(held).toHaveLength(3))
    await act(async () => { held[2].answer(); await third })
    expect(sentTexts(held)).toEqual(['なんか、三回くらい', 'つづけて', '送ると今。'])
  })

  it('names how the words were put in only when they were put in by voice', async () => {
    const held = holdSends()
    const { view } = mountTab()
    let spoken, typed
    act(() => { spoken = view.result.current.sendMessage('待って', SID, { voice: 'conversation' }) })
    await waitFor(() => expect(held).toHaveLength(1))
    expect(JSON.parse(held[0].options.body).voice).toBe('conversation')
    await act(async () => { held[0].answer(); await spoken })
    act(() => { typed = view.result.current.sendMessage('打った文') })
    await waitFor(() => expect(held).toHaveLength(2))
    expect(JSON.parse(held[1].options.body)).not.toHaveProperty('voice')
    await act(async () => { held[1].answer(); await typed })
  })

  it('names it for a message that carries attachments too', async () => {
    const held = holdSends()
    const { view } = mountTab({ [SID]: [{ file: { name: 'a.png' }, url: 'blob:a' }] })
    let spoken
    act(() => { spoken = view.result.current.sendMessage('見て', SID, { voice: 'conversation' }) })
    await waitFor(() => expect(held).toHaveLength(1))
    expect(held[0].options.body.get('voice')).toBe('conversation')
    await act(async () => { held[0].answer(); await spoken })
  })

  it.each([
    ['a message', {}],
    ['a message with attachments', { [SID]: [{ file: { name: 'a.png' }, url: 'blob:a' }] }],
  ])('a send of a draft filled by voice that failed gets the mark back with the text (%s)', async (_, attachments) => {
    vi.stubGlobal('alert', vi.fn())
    unmarkDraftVoice(SID)
    apiFetch.mockImplementation(async (path) => (
      path.startsWith(`/pty/${SID}/send`) ? { ok: false, status: 500, json: async () => ({ ok: false }) } : { ok: true, json: async () => ({}) }))
    const { view } = mountTab(attachments)
    await act(async () => { await view.result.current.sendMessage('声で入れた文', SID, { voice: 'input' }) })
    expect(view.result.current.draft).toBe('声で入れた文')
    expect(isDraftVoice(SID)).toBe(true)
    unmarkDraftVoice(SID)
    await act(async () => { await view.result.current.sendMessage('打った文') })
    expect(isDraftVoice(SID)).toBe(false)
    vi.unstubAllGlobals()
  })

  it('a held send of a draft filled by voice that was not taken after all gets the mark back', async () => {
    unmarkDraftVoice(SID)
    apiFetch.mockImplementation(async (path) => (
      path.startsWith(`/pty/${SID}/send`) ? { ok: true, json: async () => ({ ok: true, held: true }) } : { ok: true, json: async () => ({}) }))
    const { view } = mountTab()
    await act(async () => { await view.result.current.sendMessage('声で入れた文', SID, { voice: 'input' }) })
    const [bubble] = view.result.current.messages.filter(m => m.role === 'user')
    expect(isDraftVoice(SID)).toBe(false)
    await act(async () => { events.emit({ type: 'send_failed', sid: SID, send_id: bubble.send_id }) })
    await waitFor(() => expect(isDraftVoice(SID)).toBe(true))
  })

  it('attachments an earlier send still carries are not sent again by a later one', async () => {
    const held = holdSends()
    const file = { file: { name: 'a.png' }, url: 'blob:a' }
    const { view, clearAttachments } = mountTab({ [SID]: [file] })
    let first, second
    act(() => { first = view.result.current.sendMessage('見て') })
    await waitFor(() => expect(held).toHaveLength(1))
    act(() => { second = view.result.current.sendMessage('もう一つ') })
    await act(async () => { held[0].answer(); await first })
    await waitFor(() => expect(held).toHaveLength(2))
    await act(async () => { held[1].answer(); await second })
    expect(held.map(h => h.path)).toEqual([`/pty/${SID}/send-with-files`, `/pty/${SID}/send`])
    expect(clearAttachments).toHaveBeenCalledWith(SID)
  })
})

describe('a send marked "Not delivered" leaves a line in the record', () => {
  beforeEach(() => { apiFetch.mockReset() })

  const logged = () => apiFetch.mock.calls.filter(([path]) => path === '/log/sw').map(([, options]) => options.jsonBody)

  it('says the error when the POST itself failed (= the screen gave up waiting)', async () => {
    apiFetch.mockImplementation((path) => {
      if (path === `/pty/${SID}/send`) return Promise.reject(Object.assign(new Error('signal is aborted'), { name: 'AbortError' }))
      return Promise.resolve({ ok: true, json: async () => ({}) })
    })
    const { view } = mountTab()
    await act(async () => { await view.result.current.sendMessage('届いた?') })
    expect(view.result.current.messages.find(m => m.role === 'user').sendFailed).toBe(true)
    const [line] = logged()
    expect(line).toMatchObject({ stage: 'send:failed', sid: SID, path: 'text', status: null, error: 'AbortError: signal is aborted', textLen: 4, tries: 3 })
    expect(typeof line.elapsedMs).toBe('number')
  })

  it('posts again with the same key when the first try got no answer, and the bubble stays delivered', async () => {
    const sends = []
    apiFetch.mockImplementation((path, options) => {
      if (path !== `/pty/${SID}/send`) return Promise.resolve({ ok: true, json: async () => ({}) })
      sends.push(options)
      if (sends.length === 1) return Promise.reject(new TypeError('Load failed'))   // the connection iOS closed behind
      return Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: true, confirmed: true }) })
    })
    const { view } = mountTab()
    await act(async () => { await view.result.current.sendMessage('戻ってすぐ') })
    expect(sends).toHaveLength(2)
    expect(sends.map(o => o.headers['Idempotency-Key'])).toEqual([sends[0].headers['Idempotency-Key'], sends[0].headers['Idempotency-Key']])
    expect(view.result.current.messages.find(m => m.role === 'user').sendFailed).toBeFalsy()
    expect(logged()).toEqual([])
  })

  it('does not post again when the backend answered, even with ok false', async () => {
    let posts = 0
    apiFetch.mockImplementation((path) => {
      if (path !== `/pty/${SID}/send`) return Promise.resolve({ ok: true, json: async () => ({}) })
      posts += 1
      return Promise.resolve({ ok: false, status: 404, json: async () => ({ detail: 'gone' }) })
    })
    const { view } = mountTab()
    await act(async () => { await view.result.current.sendMessage('閉じたタブ') })
    expect(posts).toBe(1)
    expect(logged()).toEqual([expect.objectContaining({ path: 'text', status: 404, tries: 1 })])
  })

  it("says the status and the backend's reason when the backend answered that it did not type", async () => {
    apiFetch.mockImplementation((path) => {
      if (path === `/pty/${SID}/send`) return Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: false, reason: 'not_ready' }) })
      return Promise.resolve({ ok: true, json: async () => ({}) })
    })
    const { view } = mountTab()
    await act(async () => { await view.result.current.sendMessage('まだ?') })
    expect(logged()).toEqual([expect.objectContaining({ path: 'text', status: 200, error: null, reason: 'not_ready' })])
  })

  it('writes nothing when the send went through', async () => {
    apiFetch.mockImplementation(() => Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: true }) }))
    const { view } = mountTab()
    await act(async () => { await view.result.current.sendMessage('ok') })
    expect(logged()).toEqual([])
  })
})
