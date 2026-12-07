// 別のタブの claude から届いた連絡を見分ける。
//
// backend の `POST /agent-messages` は、 本文に「誰から」 の封筒を付けて宛先のタブへ打つ。 宛先の
// 記録では人が打った発話と同じ行になるので、 見分けられるのは本文の形だけ。 1 行目 (= OPENING) は
// backend の `routes/agent_messages.py` と同じ文字列で、 backend の test が両者の一致を見ている。
// 別の機械のタブから届いた連絡は 1 行目が別の文 (= REMOTE_OPENING) で、 封筒の形は同じ。

export const AGENT_MESSAGE_OPENING =
  'Message from another session, relayed by the client (the operator did not type this):'
export const AGENT_MESSAGE_REMOTE_OPENING =
  'Message from a session on another machine, relayed by the client (the operator did not type this):'
const OPENINGS = [AGENT_MESSAGE_OPENING, AGENT_MESSAGE_REMOTE_OPENING]

// 送り主のタブで人が最後に打った発話。 backend が封筒の先頭に入れる (= 在る時だけ)。
const OPERATOR_SAID = /^<operator-said>\n([\s\S]*?)\n<\/operator-said>\n?/
// backend は中身の側の「封筒のタグと同じ形」 を &lt; に替えて届ける。 表示では元に戻す。
const restore = (text) => text.replace(/&lt;(\/?)(agent-message|operator-said|session-rollover|ticket-answer)/g, '<$1$2')

// 票を渡す 1 行 (= backend の `tickets/ticket_pass.py`) は、 タグに `ticket="<id>"` を 1 つ足して届く。
const ENVELOPE = /^<agent-message from="([^"\n]*)" session="([^"\n]*)"(?: ticket="([^"\n]*)")?>\n([\s\S]*)\n<\/agent-message>\s*$/

/** 封筒の付いた発話なら { from, session, text, operatorSaid, remote, ticket } (= 送り主のタブ名 / タブ id /
 *  本文 / 送り主のタブで人が打った発話、 無ければ null / 別の機械から届いたか / 渡された票の id、 無ければ null)、
 *  違えば null。 */
export function parseAgentMessage(text) {
  if (typeof text !== 'string') return null
  // 端末への貼り付けを claude が包んで記録した分は、 backend が外してから渡す (= jsonl/events.py)。
  const trimmed = text.trimStart()
  const opening = OPENINGS.find((line) => trimmed.startsWith(line))
  if (!opening) return null
  const m = ENVELOPE.exec(trimmed.slice(opening.length).trimStart())
  if (!m) return null
  const remote = opening === AGENT_MESSAGE_REMOTE_OPENING
  // 人の発話は機械を跨がない。 別の機械からの封筒に同じ形の物が在っても、 本文として出す。
  const said = remote ? null : OPERATOR_SAID.exec(m[4])
  const body = said ? m[4].slice(said[0].length) : m[4]
  return {
    from: m[1], session: m[2], text: restore(body), operatorSaid: said ? restore(said[1]) : null, remote,
    ticket: m[3] ?? null,
  }
}

// 自動の入れ替え (= 会話を締めて、 同じタブで新しい会話を起動し直す) で backend が打つ発話。 締めを頼む発話
// (= phase="close") と、 起動し直した会話の最初の発話 (= phase="start") が在る。 1 行目は backend の
// `core/jsonl_predicates.py` と同じ文字列で、 backend の test が両者の一致を見ている。
export const ROLLOVER_OPENING =
  'Automatic session rollover, sent by the client (the operator did not type this):'

const ROLLOVER = /^<session-rollover phase="(close|start)"((?: [a-z_]+="[^"\n]*")*)>\n([\s\S]*)\n<\/session-rollover>\s*$/

const attribute = (attributes, name) => {
  const m = new RegExp(` ${name}="([^"\n]*)"`).exec(attributes)
  return m ? m[1] : null
}

/** 自動の入れ替えの発話なら { phase, reason, contextPct, idleMinutes, text } (= 締めか起動か / 締めを頼んだ
 *  理由 `context` か `idle` / その時の context の割合 / 静かだった分数 / 本文)、 違えば null。
 *  起動の発話は reason と数字を持たない (= null)。 */
export function parseRollover(text) {
  if (typeof text !== 'string') return null
  const trimmed = text.trimStart()
  if (!trimmed.startsWith(ROLLOVER_OPENING)) return null
  const m = ROLLOVER.exec(trimmed.slice(ROLLOVER_OPENING.length).trimStart())
  if (!m) return null
  const number = (name) => {
    const value = attribute(m[2], name)
    return value !== null && /^\d+$/.test(value) ? Number(value) : null
  }
  return {
    phase: m[1],
    reason: attribute(m[2], 'reason'),
    contextPct: number('context_pct'),
    idleMinutes: number('idle_minutes'),
    text: restore(m[3]),
  }
}

// backend がエージェントの階層ごとに立てたタブの、 最初の発話。 1 行目は backend の
// `jsonl/jsonl_predicates.py` と同じ文字列で、 backend の test が両者の一致を見ている。
export const TAB_OPEN_OPENING =
  'Tab opened by the client for its tier (the operator did not type this):'

const TAB_OPEN = /^<tab-open>\n([\s\S]*?)\n<\/tab-open>\s*$/

/** 階層のタブの最初の発話なら { tier } (= 立てた階層。 `tier=` の行が無ければ null)、 違えば null。 */
export function parseTabOpen(text) {
  if (typeof text !== 'string') return null
  const trimmed = text.trimStart()
  if (!trimmed.startsWith(TAB_OPEN_OPENING)) return null
  const m = TAB_OPEN.exec(trimmed.slice(TAB_OPEN_OPENING.length).trimStart())
  if (!m) return null
  const line = m[1].split('\n').find((l) => l.startsWith('tier='))
  return { tier: line ? line.slice('tier='.length).trim() : null }
}

// backend が自分で書いて打つ連絡 (= 口座を移した時の続けての連絡、 上限が戻った時の連絡、 口座の止める線で止める連絡と続ける連絡、
// 裏の命令で入れ替えを待たせた連絡、 報告せずに止まった子の連絡、 別の機械への預かりの連絡、 操作者の答えを票を持つタブへ届けた連絡、 持つタブが閉じられて票が戻った連絡、 操作者が決めを戻すよう求めた連絡)。 1 行目は backend の
// `jsonl/jsonl_predicates.py` と同じ文字列で、 backend の test が両者の一致を見ている。 連絡の種類は次の block が言う。
export const CLIENT_NOTICE_OPENING = 'Sent by the client (the operator did not type this):'

// `session-rollover` here is the notice ahead of the rollover's line (`phase="notice"`), typed with this opening.
const NOTICE = /^<(account-move|account-hold|limit-resume|rollover-held|session-rollover|child-stopped|peer-outbox|ticket-answer|ticket-returned|ticket-overturn)((?: [a-z_]+="[^"\n]*")*)>\n([\s\S]*)\n<\/\1>\s*$/

/** client の連絡なら { kind, from, to, account, phase, title, contextPct, commandCount, ticket, text } (= 連絡の種類 (block の名前) /
 *  口座を移した連絡の移る前と後の口座、 別の機械への連絡の宛先 / 止める線の連絡と上限が戻った連絡の口座 / 止める線の連絡の
 *  `stop` か `continue` / 止まった子の題 / 入れ替えを待たせた連絡の context の割合と待っている命令の数 / 答えを届けた票・戻ってきた票・決めを戻すよう求めた票の id (= `ticket-answer`・`ticket-returned`・`ticket-overturn`)、 無い欄は null / 本文)、 違えば null。 */
export function parseClientNotice(text) {
  if (typeof text !== 'string') return null
  const trimmed = text.trimStart()
  if (!trimmed.startsWith(CLIENT_NOTICE_OPENING)) return null
  const m = NOTICE.exec(trimmed.slice(CLIENT_NOTICE_OPENING.length).trimStart())
  if (!m) return null
  return {
    kind: m[1],
    from: attribute(m[2], 'from'),
    to: attribute(m[2], 'to'),
    account: attribute(m[2], 'account'),
    phase: attribute(m[2], 'phase'),
    title: attribute(m[2], 'title'),
    contextPct: attribute(m[2], 'context_pct'),
    commandCount: attribute(m[2], 'commands'),
    ticket: attribute(m[2], 'ticket'),
    text: m[3],
  }
}

/** client の連絡の吹き出しの見出し (`notice` は `parseClientNotice` の答え、 `t` は翻訳の関数)。 */
export function noticeLabel(notice, t) {
  switch (notice.kind) {
    case 'account-move':
      return t('chat.notice_account_move', { from: notice.from ?? '?', to: notice.to ?? '?' })
    case 'account-hold':
      return t(notice.phase === 'continue' ? 'chat.notice_account_hold_continue' : 'chat.notice_account_hold_stop',
        { account: notice.account ?? '?' })
    case 'rollover-held':
      return t('chat.notice_rollover_held')
    case 'session-rollover':
      return t('chat.notice_rollover_ahead')
    case 'child-stopped':
      return t('chat.notice_child_stopped', { title: notice.title ?? '?' })
    case 'peer-outbox':
      return t('chat.notice_peer_outbox', { to: notice.to ?? '?' })
    case 'ticket-answer':
      return t('chat.notice_ticket_answer', { id: notice.ticket ?? '?' })
    case 'ticket-returned':
      return t('chat.notice_ticket_returned', { id: notice.ticket ?? '?' })
    case 'ticket-overturn':
      return t('chat.notice_ticket_overturn', { id: notice.ticket ?? '?' })
    default:
      return t('chat.notice_limit_resume', { account: notice.account ?? '?' })
  }
}

// The line of each command a held rollover's words list (`backend/rollover/held_envelope.py`).
const HELD_COMMAND_LINE = /^- pid \d+, /gm

/** The one line the screen shows in place of a notice's words, built from the block's attributes in the screen's
 *  language (the words in the block are written for the agent). A notice written before the block had `commands`
 *  counts the commands its words list. null for a notice shown with its own words. */
export function noticeSentence(notice, t) {
  if (notice.kind === 'session-rollover') return t('chat.notice_rollover_ahead_body', { pct: notice.contextPct ?? '?' })
  if (notice.kind !== 'rollover-held') return null
  const listed = notice.text.match(HELD_COMMAND_LINE)?.length
  const count = notice.commandCount ?? (listed ? String(listed) : '?')
  return t('chat.notice_rollover_held_body', { pct: notice.contextPct ?? '?', count })
}

// The user row Claude Code writes when a turn is interrupted. The same pattern as `INTERRUPT_USER_RE` of the backend's
// `jsonl/jsonl_predicates.py`; a backend test compares the two.
const INTERRUPT_MARK = /^\s*\[request interrupted by user(?: for tool use)?\]\s*$/i

/** { duringTool } when the text is Claude Code's mark of an interrupted turn (duringTool = a tool was running),
 *  null otherwise. */
export function parseInterrupt(text) {
  if (typeof text !== 'string' || !INTERRUPT_MARK.test(text)) return null
  return { duringTool: /for tool use/i.test(text) }
}

/** 端末から入ったが人が打っていない発話か (= 別のタブからの連絡、 自動の入れ替えの発話、 階層のタブの最初の発話、
 *  client の連絡、 中断の印)。 */
export const isClientMessage = (text) => !!(
  parseAgentMessage(text) || parseRollover(text) || parseTabOpen(text) || parseClientNotice(text) || parseInterrupt(text)
)
