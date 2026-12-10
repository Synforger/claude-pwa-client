// @vitest-environment jsdom
//
// A message sent from the side panel of VS Code, as the chat and the drawer of the last answer show it.
import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, cleanup, fireEvent, act } from '@testing-library/react'

vi.mock('../../../src/features/file-preview/openPath.js', () => ({ openLinkedPath: () => {} }))

import MessageItem from '../../../src/features/chat/MessageItem.jsx'
import OperatorReplyDock from '../../../src/features/operator-reply/OperatorReplyDock.jsx'
import { setSessions, setActiveId } from '../../../src/state/sessions.js'
import { setMessagesFor, removeMessagesFor } from '../../../src/state/messages.js'

const SID = 'ses_ide'
const RECORDED = 'ここは何? [VS Code proj: ~/proj/a.py:3-9 選択中]'

const store = new Map()
globalThis.localStorage = {
  getItem: key => (store.has(key) ? store.get(key) : null),
  setItem: (key, value) => { store.set(key, String(value)) },
  removeItem: key => { store.delete(key) },
}

afterEach(() => {
  cleanup()
  act(() => { removeMessagesFor(SID) })
  setSessions([])
})

describe('a message from VS Code on the screen', () => {
  it('shows in its bubble as it was typed', () => {
    const { container } = render(<MessageItem msg={{ id: 'u1', role: 'user', text: RECORDED }} onOpenFile={() => {}} />)
    expect(container.textContent).toContain('ここは何?')
    expect(container.textContent).not.toContain('VS Code')
  })

  it('shows as it was typed in the heading of the last answer', () => {
    setSessions([{ id: SID, agent_id: 'agent_a', title: 'Desk', created_at: 1 }])
    setActiveId(SID)
    act(() => setMessagesFor(SID, [
      { role: 'user', uuid: 'u1', text: RECORDED, ts: 1000 },
      { role: 'agent', uuid: 'a1', text: 'これです', tools: [], ts: 2000 },
    ]))
    const { getByTestId } = render(<OperatorReplyDock />)
    fireEvent.click(getByTestId('operator-reply-knob'))
    expect(getByTestId('operator-reply-prompt').textContent).toBe('ここは何?')
  })
})
