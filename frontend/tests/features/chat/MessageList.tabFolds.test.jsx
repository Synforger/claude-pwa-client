// @vitest-environment jsdom
//
// Messages from other tabs, and the replies to them, stand as one line in the conversation.
import { describe, it, expect, afterEach, beforeEach } from 'vitest'
import { render, cleanup, fireEvent } from '@testing-library/react'
import MessageList from '../../../src/features/chat/MessageList.jsx'
import { AGENT_MESSAGE_OPENING, CLIENT_NOTICE_OPENING, ROLLOVER_OPENING } from '../../../src/features/chat/agentMessage.js'
import { setLang } from '../../../src/state/locale.js'

beforeEach(() => setLang('ja'))
afterEach(cleanup)

let serial = 0
const row = (fields) => {
  serial += 1
  return { id: `m${serial}`, ts: serial, ...fields }
}
const asked = (text) => row({ role: 'user', text })
const answered = (text) => row({ role: 'agent', text, meta: { stop_reason: 'end_turn' } })
const working = (text) => row({ role: 'agent', text, tools: [{ id: `t${serial}`, name: 'Bash', label: 'ls' }] })
const sent = (from, body) => asked(`${AGENT_MESSAGE_OPENING}\n<agent-message from="${from}" session="ses_${from}">\n${body}\n</agent-message>`)

const noop = () => {}
const list = (messages) => (
  <MessageList scrollerDomRef={{ current: null }} onScroll={noop} viewMode="chat" displayMessages={messages} onOpenFile={noop} />
)
const show = (messages) => render(list(messages))
const rowsOf = (container) => [...container.querySelector('.messages').children].map((node) => node.textContent)
const foldLines = (view) => view.queryAllByTestId('tab-message-fold').map((node) => node.textContent)

describe('messages from other tabs in the conversation', () => {
  it('three messages that arrive after the answer each get a line, and the reply that ends each turn stands under it', () => {
    const view = show([
      asked('進みはどうですか'), answered('半分まで終わりました'),
      sent('統括', '進み 1'), answered('受け取り 1'),
      sent('番人', '進み 2'), working('確かめます 2'), answered('受け取り 2'),
      sent('資料', '進み 3'), answered('受け取り 3'),
    ])
    expect(foldLines(view)).toEqual(['📨 統括 から連絡▸', '📨 番人 から連絡 · 返事 1 件▸', '📨 資料 から連絡▸'])
    const rows = rowsOf(view.container)
    expect(rows).toHaveLength(8)
    expect(rows[1]).toContain('半分まで終わりました')
    expect([rows[3], rows[5], rows[7]]).toEqual([
      expect.stringContaining('受け取り 1'), expect.stringContaining('受け取り 2'), expect.stringContaining('受け取り 3'),
    ])
    expect(view.container.textContent).not.toContain('確かめます 2')
    expect(view.container.textContent).not.toContain('進み 1')
  })

  it('the reply that ends the turn a message started stands outside the line, and what came before it stays in', () => {
    const view = show([
      asked('問い'), answered('答え'),
      sent('統括', '直してください'), working('原因を調べます'), answered('直して入れました。次は配備です'),
    ])
    expect(foldLines(view)).toEqual(['📨 統括 から連絡 · 返事 1 件▸'])
    expect(view.container.textContent).not.toContain('原因を調べます')
    const rows = rowsOf(view.container)
    expect(rows).toHaveLength(4)
    expect(rows[3]).toContain('直して入れました。次は配備です')
  })

  it('the line opens on a press and folds again on the next, and stays open as more arrives', () => {
    const messages = [asked('問い'), answered('答え'), sent('統括', '進み 1'), working('調べます 1'), answered('受け取り 1')]
    const view = show(messages)
    expect(foldLines(view)).toEqual(['📨 統括 から連絡 · 返事 1 件▸'])
    expect(view.container.textContent).toContain('受け取り 1')
    expect(view.container.textContent).not.toContain('調べます 1')
    fireEvent.click(view.getByTestId('tab-message-fold'))
    expect(view.getByTestId('relayed-from').textContent).toContain('統括')
    expect(view.container.textContent).toContain('調べます 1')
    view.rerender(list([...messages, sent('番人', '進み 2'), working('調べます 2'), answered('受け取り 2')]))
    expect(view.container.textContent).toContain('調べます 1')
    expect(view.container.textContent).not.toContain('調べます 2')
    expect(view.container.textContent).toContain('受け取り 2')
    fireEvent.click(view.getAllByTestId('tab-message-fold')[0])
    expect(view.container.textContent).not.toContain('調べます 1')
    expect(view.getAllByTestId('tab-message-fold')[0].getAttribute('aria-expanded')).toBe('false')
  })

  it("a message that arrives in the middle of the operator's turn folds alone, and the replies stay", () => {
    const view = show([
      asked('調べてください'), working('調べます'),
      sent('統括', '途中の連絡'),
      working('続きを見ます'), answered('原因は設定でした'),
    ])
    expect(foldLines(view)).toEqual(['📨 統括 から連絡▸'])
    expect(view.container.textContent).toContain('続きを見ます')
    expect(view.container.textContent).toContain('原因は設定でした')
    expect(view.container.textContent).not.toContain('途中の連絡')
  })

  it('a message that arrives in the middle of a turn another message started shares its line', () => {
    const view = show([
      asked('問い'), answered('答え'),
      sent('統括', '頼み'), working('直します'), sent('統括', '追いの連絡'), answered('直しました'),
    ])
    expect(foldLines(view)).toEqual(['📨 連絡 2 件 · 返事 1 件▸'])
    expect(rowsOf(view.container)).toHaveLength(4)
    expect(view.container.textContent).toContain('直しました')
    expect(view.container.textContent).not.toContain('直します')
  })

  it("the report of a child folds like any message, and the operator's next turn does not", () => {
    const view = show([
      asked('子に渡してください'), answered('渡しました'),
      sent('票14 連絡を畳む', '## やったこと'), answered('子の報告を確かめました'),
      asked('どうなりましたか'), answered('入りました'),
    ])
    expect(foldLines(view)).toEqual(['📨 票14 連絡を畳む から連絡▸'])
    expect(view.container.textContent).toContain('子の報告を確かめました')
    expect(view.container.textContent).toContain('どうなりましたか')
    expect(view.container.textContent).toContain('入りました')
  })

  it("the client's own notices and the replies to them are not folded", () => {
    const view = show([
      asked('問い'), answered('答え'),
      sent('統括', '進み'), answered('受け取り'),
      asked(`${CLIENT_NOTICE_OPENING}\n<ticket-answer ticket="home-261210-01">\nyes\n</ticket-answer>`),
      answered('答えを受けて進めます'),
      asked(`${ROLLOVER_OPENING}\n<session-rollover phase="start">\n引き継ぎ\n</session-rollover>`),
      answered('続きから始めます'),
    ])
    expect(foldLines(view)).toHaveLength(1)
    expect(view.getByTestId('client-notice-label')).toBeTruthy()
    expect(view.getByTestId('rollover-label')).toBeTruthy()
    expect(view.container.textContent).toContain('答えを受けて進めます')
    expect(view.container.textContent).toContain('続きから始めます')
  })

  it('a question to the operator shows, with what follows it', () => {
    const question = { tool_use_id: 'q1', questions: [{ question: 'どちらにしますか', options: [{ label: '案 A' }] }], answered: false }
    const view = show([
      asked('問い'), answered('答え'),
      sent('統括', '判断が要ります'), row({ role: 'agent', text: '確認させてください', askUserQuestion: question }),
    ])
    expect(view.container.textContent).toContain('確認させてください')
    expect(view.container.textContent).toContain('どちらにしますか')
    expect(foldLines(view)).toEqual(['📨 統括 から連絡▸'])
  })

  it('the turn that a finished background task starts is not folded', () => {
    const view = show([
      asked('試験を流してください'), answered('流して待ちます'),
      sent('統括', '進み'), answered('受け取り'),
      row({ role: 'system', kind: 'task', summary: 'tests' }),
      answered('試験は全部通りました'),
    ])
    expect(view.container.textContent).toContain('試験は全部通りました')
    expect(foldLines(view)).toEqual(['📨 統括 から連絡▸'])
  })

  it('a conversation the operator never typed in shows everything', () => {
    const view = show([sent('親', '渡す仕事'), answered('始めます')])
    expect(foldLines(view)).toEqual([])
    expect(view.container.textContent).toContain('始めます')
  })
})
