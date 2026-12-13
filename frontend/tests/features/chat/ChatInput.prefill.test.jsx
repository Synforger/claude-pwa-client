// @vitest-environment jsdom
//
// The sentence Deck writes for the conversation "Talk ›" sends the operator to: it appears in the input field when the screen moves to that tab (or
// when the tab is the one on screen already), it is never sent by itself, and a field that holds what the operator was typing keeps it.
import React, { useState } from 'react'
import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, cleanup, fireEvent, act } from '@testing-library/react'
import ChatInput from '../../../src/features/chat/ChatInput.jsx'
import { getSnapshot, setPrefill } from '../../../src/state/inputPrefill.js'

vi.mock('../../../src/features/voice/VoiceButtons.jsx', () => ({ default: () => null }))

const ATTACHMENTS = []
const onSend = vi.fn()

function Harness({ sid }) {
  const [input, setInput] = useState({ b: 'draft of b' })
  return (
    <ChatInput
      activeSid={sid} activeSession={{ id: sid }} input={input} setInput={setInput} inputDisabled={false}
      showStopButton={false} onStop={() => {}} onSend={onSend} currentAttachments={ATTACHMENTS}
      sendFailedText={null} onSendFailedConsumed={() => {}} stopUnavailable={false}
      onStopRecovered={() => {}}
    />
  )
}

afterEach(() => {
  cleanup()
  onSend.mockReset()
  act(() => { for (const sid of Object.keys(getSnapshot())) setPrefill(sid, '') })
})

describe('the sentence Deck writes in the input field', () => {
  it('is in the field of the tab the screen moves to, and is not sent', () => {
    const view = render(<Harness sid="a" />)
    act(() => setPrefill('c', '提案『地図』について: '))
    expect(view.getByTestId('chat-input').value).toBe('')
    view.rerender(<Harness sid="c" />)
    expect(view.getByTestId('chat-input').value).toBe('提案『地図』について: ')
    expect(onSend).not.toHaveBeenCalled()
    expect(getSnapshot().c).toBeUndefined()
  })

  it('is written at once when the tab is the one on screen and its field is empty', () => {
    const view = render(<Harness sid="a" />)
    act(() => setPrefill('a', '『題』の答えについて: '))
    expect(view.getByTestId('chat-input').value).toBe('『題』の答えについて: ')
    expect(onSend).not.toHaveBeenCalled()
  })

  it('does not overwrite what the operator was typing, in the tab on screen or in the tab the screen moves to', () => {
    const view = render(<Harness sid="a" />)
    const field = view.getByTestId('chat-input')
    fireEvent.change(field, { target: { value: 'half a sentence' } })
    act(() => setPrefill('a', '提案『x』について: '))
    expect(field.value).toBe('half a sentence')
    act(() => setPrefill('b', '提案『y』について: '))
    view.rerender(<Harness sid="b" />)
    expect(field.value).toBe('draft of b')
    expect(getSnapshot().b).toBeUndefined()
  })
})
