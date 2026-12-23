// @vitest-environment jsdom
//
// The words of the input-only listening in the input field: added behind the draft of their tab, not while a conversion
// of the keyboard is open, and the draft is marked "filled by voice" until it is emptied or sent.
import React, { useState } from 'react'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, cleanup, fireEvent, act } from '@testing-library/react'
import ChatInput from '../../../src/features/chat/ChatInput.jsx'
import { useChatStorage } from '../../../src/features/chat/useChatStorage.js'
import { joinSpoken } from '../../../src/features/chat/joinSpoken.js'
import { appendSpoken, getSnapshot as spokenOf, takeSpoken } from '../../../src/state/spokenText.js'
import { isDraftVoice, unmarkDraftVoice } from '../../../src/state/draftVoice.js'

vi.mock('../../../src/features/voice/VoiceButtons.jsx', () => ({ default: () => null }))

const ATTACHMENTS = []
const SESSIONS = [{ id: 'a' }, { id: 'b' }]
const onSend = vi.fn()

function Field({ sid, input, setInput }) {
  return (
    <ChatInput
      activeSid={sid} activeSession={{ id: sid }} input={input} setInput={setInput} inputDisabled={false}
      showStopButton={false} onStop={() => {}} onSend={onSend} currentAttachments={ATTACHMENTS}
      sendFailedText={null} onSendFailedConsumed={() => {}} stopUnavailable={false}
      onStopRecovered={() => {}}
    />
  )
}

function Harness({ sid }) {
  const [input, setInput] = useState({})
  return (
    <>
      <Field sid={sid} input={input} setInput={setInput} />
      <output data-testid="drafts">{JSON.stringify(input)}</output>
    </>
  )
}

// the drafts as the app keeps them: saved to localStorage and read back after a reload
function Stored({ sid }) {
  const { input, setInput } = useChatStorage(SESSIONS)
  return <Field sid={sid} input={input} setInput={setInput} />
}

const wait = () => act(() => new Promise((resolve) => setTimeout(resolve, 0)))
const speak = async (sid, text) => { act(() => appendSpoken(sid, text)); await wait() }

function mount(component = Harness) {
  const view = render(React.createElement(component, { sid: 'a' }))
  return {
    view,
    field: () => view.getByTestId('chat-input'),
    drafts: () => JSON.parse(view.getByTestId('drafts').textContent),
    type(text) { fireEvent.change(view.getByTestId('chat-input'), { target: { value: text } }) },
    async go(sid) { view.rerender(React.createElement(component, { sid })); await wait() },
    send() { fireEvent.click(view.getByTestId('chat-send-button')) },
  }
}

beforeEach(() => {
  localStorage.clear()
  onSend.mockReset()
  for (const sid of Object.keys(spokenOf())) takeSpoken(sid)
  unmarkDraftVoice('a')
  unmarkDraftVoice('b')
})
afterEach(cleanup)

describe('joinSpoken', () => {
  it('puts a space after Latin text and nothing after Japanese text, a space or a line break', () => {
    expect(joinSpoken('', 'あ')).toBe('あ')
    expect(joinSpoken('see PR #792', 'next')).toBe('see PR #792 next')
    expect(joinSpoken('直した。', '次は')).toBe('直した。次は')
    expect(joinSpoken('one ', 'two')).toBe('one two')
    expect(joinSpoken('一行目\n', '二行目')).toBe('一行目\n二行目')
  })
})

describe('words added to the field', () => {
  it('go behind what is there, keep what was typed, and leave the cursor at the end', async () => {
    const s = mount()
    s.type('ファイル名は')
    await speak('a', 'これです。')
    await speak('a', '次もお願いします。')
    expect(s.field().value).toBe('ファイル名はこれです。次もお願いします。')
    expect(s.field().selectionStart).toBe(s.field().value.length)
    expect(onSend).not.toHaveBeenCalled()
  })

  it('wait while a conversion is open, and go in once it closes', async () => {
    const s = mount()
    fireEvent.compositionStart(s.field())
    s.type('へんかん')
    await speak('a', '声の文')
    expect(s.field().value).toBe('へんかん')
    s.type('変換')
    fireEvent.compositionEnd(s.field())
    await wait()
    expect(s.field().value).toBe('変換声の文')
  })

  it('for another tab go behind its draft, which shows them when the screen moves there', async () => {
    const s = mount()
    await speak('b', 'b への文')
    expect(s.field().value).toBe('')
    expect(s.drafts().b).toBe('b への文')
    await s.go('b')
    expect(s.field().value).toBe('b への文')
  })
})

describe('the mark of a draft filled by voice', () => {
  it('is sent with the draft, through hand edits, and is gone after the send', async () => {
    const s = mount()
    await speak('a', '聞こえた文')
    s.type('聞こえた文を直した')
    s.send()
    expect(onSend).toHaveBeenLastCalledWith('聞こえた文を直した', { voice: 'input' })
    s.type('打った文')
    s.send()
    expect(onSend).toHaveBeenLastCalledWith('打った文')
  })

  it('is gone once the draft is emptied', async () => {
    const s = mount()
    await speak('a', '聞こえた文')
    s.type('')
    s.type('打ち直し')
    s.send()
    expect(onSend).toHaveBeenLastCalledWith('打ち直し')
  })

  it('stays with its tab when the screen moves to another and back', async () => {
    const s = mount()
    await speak('a', '聞こえた文')
    await s.go('b')
    s.type('b で打った文')
    s.send()
    expect(onSend).toHaveBeenLastCalledWith('b で打った文')
    await s.go('a')
    s.send()
    expect(onSend).toHaveBeenLastCalledWith('聞こえた文', { voice: 'input' })
  })

  it('is saved with the drafts when the page goes, and read back after a reload', async () => {
    const s = mount(Stored)
    await speak('a', '聞こえた文')
    act(() => { window.dispatchEvent(new Event('pagehide')) })
    expect(JSON.parse(localStorage.getItem('cpc_input')).a).toBe('聞こえた文')
    expect(JSON.parse(localStorage.getItem('cpc_v1_input_voice'))).toEqual(['a'])
    s.view.unmount()
    // the page loaded again: new modules read what was saved
    vi.resetModules()
    const reloaded = await import('../../../src/state/draftVoice.js')
    expect(reloaded.isDraftVoice('a')).toBe(true)
    expect(reloaded.isDraftVoice('b')).toBe(false)
    expect(isDraftVoice('a')).toBe(true)
  })
})
