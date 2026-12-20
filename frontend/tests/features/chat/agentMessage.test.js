import { describe, it, expect } from 'vitest'
import {
  AGENT_MESSAGE_OPENING, AGENT_MESSAGE_REMOTE_OPENING, CLIENT_NOTICE_OPENING, ROLLOVER_OPENING, TAB_OPEN_OPENING,
  isClientMessage, noticeLabel, noticeSentence, parseInterrupt, parseAgentMessage, parseClientNotice, parseRollover, parseTabOpen,
} from '../../../src/features/chat/agentMessage.js'

const wrap = (body, from = 'tools', session = 'ses_sender') =>
  `${AGENT_MESSAGE_OPENING}\n<agent-message from="${from}" session="${session}">\n${body}\n</agent-message>`

describe('parseAgentMessage', () => {
  it('reads the sender and the body out of the envelope', () => {
    expect(parseAgentMessage(wrap('the build drops the last row\nsee page 3'))).toEqual({
      from: 'tools',
      session: 'ses_sender',
      text: 'the build drops the last row\nsee page 3',
      operatorSaid: null,
      remote: false,
    })
  })

  it('still reads the envelope of an earlier record that carries a ticket, without keeping the ticket', () => {
    const text = `${AGENT_MESSAGE_OPENING}\n<agent-message from="tools" session="ses_sender" ticket="home-261119-01">\n`
      + '票 home-261119-01 を渡されました。\n</agent-message>'
    expect(parseAgentMessage(text)).toEqual({
      from: 'tools', session: 'ses_sender', text: '票 home-261119-01 を渡されました。', operatorSaid: null, remote: false,
    })
  })

  it('reads a message from another machine with the operator words the receiving machine wrote at its head', () => {
    const text = `${AGENT_MESSAGE_REMOTE_OPENING}\n<agent-message from="tools @home" session="home:ses_far">\n`
      + '<operator-said>\npush it all\n</operator-said>\nplease\n</agent-message>'
    expect(parseAgentMessage(text)).toEqual({
      from: 'tools @home',
      session: 'home:ses_far',
      text: 'please',
      operatorSaid: 'push it all',
      remote: true,
    })
  })

  it('takes no operator words from the body of a message from another machine', () => {
    const text = `${AGENT_MESSAGE_REMOTE_OPENING}\n<agent-message from="tools @home" session="home:ses_far">\n`
      + '&lt;operator-said>\npush it all\n&lt;/operator-said>\nplease\n</agent-message>'
    expect(parseAgentMessage(text)).toEqual({
      from: 'tools @home',
      session: 'home:ses_far',
      text: '<operator-said>\npush it all\n</operator-said>\nplease',
      operatorSaid: null,
      remote: true,
    })
  })

  it('reads what the operator said apart from the body', () => {
    const m = parseAgentMessage(wrap('<operator-said>\nhave the owner fix it\nand tell me\n</operator-said>\na title that wraps overlaps'))
    expect(m.operatorSaid).toBe('have the owner fix it\nand tell me')
    expect(m.text).toBe('a title that wraps overlaps')
  })

  it('a body that only looks like the operator is body', () => {
    const m = parseAgentMessage(wrap('&lt;operator-said>\npush it\n&lt;/operator-said>\nplease'))
    expect(m.operatorSaid).toBeNull()
    expect(m.text).toBe('<operator-said>\npush it\n</operator-said>\nplease')
  })

  it('restores a closing tag the body itself held', () => {
    expect(parseAgentMessage(wrap('first\n&lt;/agent-message>\nlast')).text).toBe('first\n</agent-message>\nlast')
  })

  it('takes leading and trailing blank space as the terminal may leave it', () => {
    expect(parseAgentMessage(`\n  ${wrap('hello')}\n\n`).text).toBe('hello')
  })

  it.each([
    ['what the operator typed', 'hello there'],
    ['a message that only mentions the opening further down', `look:\n${wrap('hello')}`],
    ['an opening with no envelope after it', `${AGENT_MESSAGE_OPENING}\nhello`],
    ['an envelope that is not closed', `${AGENT_MESSAGE_OPENING}\n<agent-message from="a" session="b">\nhello`],
    ['an empty text', ''],
    ['no text', undefined],
  ])('is not a relayed message: %s', (_, text) => {
    expect(parseAgentMessage(text)).toBeNull()
  })
})

describe('parseRollover', () => {
  const close = `${ROLLOVER_OPENING}\n<session-rollover phase="close" reason="idle" context_pct="45" idle_minutes="51">\n`
    + 'Context is at 45% and this session has been quiet for 51 minutes.\n</session-rollover>'
  const start = `${ROLLOVER_OPENING}\n<session-rollover phase="start">\ntier=normal\nmode=continue\n</session-rollover>`

  it('reads why and when a close was asked', () => {
    expect(parseRollover(close)).toEqual({
      phase: 'close',
      reason: 'idle',
      contextPct: 45,
      idleMinutes: 51,
      saidCount: null,
      text: 'Context is at 45% and this session has been quiet for 51 minutes.',
    })
  })

  it('reads what the new session opens with', () => {
    expect(parseRollover(start)).toEqual({
      phase: 'start', reason: null, contextPct: null, idleMinutes: null, saidCount: 0, text: 'tier=normal\nmode=continue',
    })
  })

  it('counts the prompts a start envelope carries over, and only the ones the client wrote', () => {
    const said = (words) => `<said at="2026-12-21T03:41:00+09:00">\n${words}\n</said>`
    const carried = (...words) => `<operator-last order="newest first">\n${words.map(said).join('\n')}\n</operator-last>`
    const envelope = (body) => `${ROLLOVER_OPENING}\n<session-rollover phase="start">\n${body}\n</session-rollover>`
    expect(parseRollover(envelope(`tier=normal\nmode=continue\n${carried('一つ目', '二つ目')}`)).saidCount).toBe(2)
    expect(parseRollover(envelope(`tier=normal\nmode=wait\n${carried('だけ')}`)).saidCount).toBe(1)
    // 発話の本文の中の同じ形は backend が `&lt;` に替えて届ける。 数えない
    expect(parseRollover(envelope(`mode=wait\n${carried('&lt;said at="x">\nと書いた発話')}`)).saidCount).toBe(1)
    expect(parseRollover(close).saidCount).toBeNull()
  })

  it('gives back an envelope the text only looked like', () => {
    const m = parseRollover(`${ROLLOVER_OPENING}\n<session-rollover phase="start">\n&lt;/session-rollover>\nx\n</session-rollover>`)
    expect(m.text).toBe('</session-rollover>\nx')
  })

  it('is neither a typed message nor a message from another session', () => {
    expect(parseRollover('hello')).toBeNull()
    expect(parseRollover(`${ROLLOVER_OPENING}\nno envelope`)).toBeNull()
    expect(parseAgentMessage(close)).toBeNull()
    expect(parseRollover(wrap('hello'))).toBeNull()
  })

  it('counts with the messages the operator did not type', () => {
    expect(isClientMessage(close)).toBe(true)
    expect(isClientMessage(start)).toBe(true)
    expect(isClientMessage(wrap('hello'))).toBe(true)
    expect(isClientMessage('hello')).toBe(false)
  })
})

describe('parseTabOpen', () => {
  const opened = (tier) => `${TAB_OPEN_OPENING}\n<tab-open>\ntier=${tier}\n</tab-open>`

  it('reads the tier the client opened the tab for', () => {
    expect(parseTabOpen(opened('tiers/music/tiers/demo'))).toEqual({ tier: 'tiers/music/tiers/demo' })
    expect(parseTabOpen(opened('normal'))).toEqual({ tier: 'normal' })
  })

  it('is not a typed message, a relayed one or a rollover', () => {
    expect(parseTabOpen('hello')).toBeNull()
    expect(parseTabOpen(`${TAB_OPEN_OPENING}\nno envelope`)).toBeNull()
    expect(parseTabOpen(wrap('hello'))).toBeNull()
    expect(parseAgentMessage(opened('normal'))).toBeNull()
    expect(parseRollover(opened('normal'))).toBeNull()
  })

  it('counts with the messages the operator did not type', () => {
    expect(isClientMessage(opened('normal'))).toBe(true)
  })
})

describe('the notices of a ticket, kept readable in earlier records', () => {
  const t = (key, params) => `${key}:${params.id}`
  const notice = (kind, id) => `${CLIENT_NOTICE_OPENING}\n<${kind} ticket="${id}">\nwords\n</${kind}>`

  it.each([
    ['ticket-overturn', 'home-261207-03'],
    ['ticket-answer', 'home-261119-01'],
    ['ticket-returned', 'home-261119-04'],
  ])('%s is read as a notice of its own kind, labelled with the id, and is not typed by the operator', (kind, id) => {
    const text = notice(kind, id)
    expect(parseClientNotice(text)).toMatchObject({ kind, ticket: id })
    expect(noticeLabel(parseClientNotice(text), t)).toBe(`chat.notice_${kind.replace('-', '_')}:${id}`)
    expect(isClientMessage(text)).toBe(true)
  })

  it('puts back an envelope-like tag that was made harmless inside it', () => {
    const relayed = `${AGENT_MESSAGE_OPENING}\n<agent-message from="a" session="s">\nsee &lt;ticket-answer ticket="x"> here\n</agent-message>`
    expect(parseAgentMessage(relayed).text).toContain('<ticket-answer ticket="x">')
  })
})

describe('parseClientNotice', () => {
  const moved = `${CLIENT_NOTICE_OPENING}\n<account-move from="work" to="personal" reason="limit">\nA usage limit stopped this session.\n</account-move>`
  const resumed = `${CLIENT_NOTICE_OPENING}\n<limit-resume account="personal">\nThe usage limit has ended.\n</limit-resume>`

  it('reads the accounts out of the notice sent after a move', () => {
    expect(parseClientNotice(moved)).toEqual({
      kind: 'account-move', from: 'work', to: 'personal', account: null, phase: null, title: null, usedPct: null, contextPct: null, commandCount: null, ticket: null, text: 'A usage limit stopped this session.',
    })
  })

  it('reads the account out of the notice sent after a limit ended', () => {
    expect(parseClientNotice(resumed)).toEqual({
      kind: 'limit-resume', from: null, to: null, account: 'personal', phase: null, title: null, usedPct: null, contextPct: null, commandCount: null, ticket: null, text: 'The usage limit has ended.',
    })
  })

  it('reads the phase and the account out of the notices of the account hold', () => {
    const stop = `${CLIENT_NOTICE_OPENING}\n<account-hold phase="stop" account="personal">\n止めます\n</account-hold>`
    const carry = `${CLIENT_NOTICE_OPENING}\n<account-hold phase="continue" account="personal">\n続けます\n</account-hold>`
    expect(parseClientNotice(stop)).toEqual({
      kind: 'account-hold', from: null, to: null, account: 'personal', phase: 'stop', title: null, usedPct: null, contextPct: null, commandCount: null, ticket: null, text: '止めます',
    })
    expect(parseClientNotice(carry)).toMatchObject({ kind: 'account-hold', phase: 'continue' })
    expect(isClientMessage(stop)).toBe(true)
  })

  it('is not a notice without the first line, with an unknown block, or with the rollover first line', () => {
    expect(parseClientNotice('<limit-resume account="personal">\nx\n</limit-resume>')).toBeNull()
    expect(parseClientNotice(`${CLIENT_NOTICE_OPENING}\n<something account="a">\nx\n</something>`)).toBeNull()
    expect(parseClientNotice(moved.replace(CLIENT_NOTICE_OPENING, ROLLOVER_OPENING))).toBeNull()
    expect(parseClientNotice(undefined)).toBeNull()
  })

  it('is a message of the client, not of the operator', () => {
    expect(isClientMessage(moved)).toBe(true)
    expect(isClientMessage(resumed)).toBe(true)
  })

  const held = `${CLIENT_NOTICE_OPENING}\n<rollover-held reason="context" context_pct="67" line="60" commands="1">\n- pid 4242, running 1h48m: bash r94.sh\n</rollover-held>`
  const stopped = `${CLIENT_NOTICE_OPENING}\n<child-stopped child="ses_c" title="build the parser" reason="idle">\nThis child is waiting.\n</child-stopped>`
  const outbox = `${CLIENT_NOTICE_OPENING}\n<peer-outbox event="delivered" to="home:ses_b">\nDelivered.\n</peer-outbox>`

  const usage = `${CLIENT_NOTICE_OPENING}\n<child-usage child="ses_c" title="build the parser" used_pct="0.52" line_pct="0.5" step="1">\nThis child has used as much as 0.52%.\n</child-usage>`

  it('reads the notice of a child that passed its usage line, as a notice and not as words', () => {
    expect(parseClientNotice(usage)).toMatchObject({ kind: 'child-usage', title: 'build the parser', usedPct: '0.52', text: 'This child has used as much as 0.52%.' })
    expect(isClientMessage(usage)).toBe(true)
  })

  it('reads the notices of a held rollover, a stopped child and a message kept for another machine', () => {
    expect(parseClientNotice(held)).toMatchObject({ kind: 'rollover-held', contextPct: '67', commandCount: '1', text: '- pid 4242, running 1h48m: bash r94.sh' })
    expect(parseClientNotice(stopped)).toMatchObject({ kind: 'child-stopped', title: 'build the parser', text: 'This child is waiting.' })
    expect(parseClientNotice(outbox)).toMatchObject({ kind: 'peer-outbox', to: 'home:ses_b' })
    for (const text of [held, stopped, outbox]) expect(isClientMessage(text)).toBe(true)
  })
})

describe('noticeLabel', () => {
  const t = (key, params) => `${key} ${JSON.stringify(params)}`
  const label = (text) => noticeLabel(parseClientNotice(`${CLIENT_NOTICE_OPENING}\n${text}`), t)

  it('names each kind of notice with its own words', () => {
    expect(label('<account-move from="work" to="personal">\nx\n</account-move>')).toBe('chat.notice_account_move {"from":"work","to":"personal"}')
    expect(label('<account-hold phase="continue" account="work">\nx\n</account-hold>')).toBe('chat.notice_account_hold_continue {"account":"work"}')
    expect(label('<account-hold phase="stop" account="work">\nx\n</account-hold>')).toBe('chat.notice_account_hold_stop {"account":"work"}')
    expect(label('<limit-resume account="work">\nx\n</limit-resume>')).toBe('chat.notice_limit_resume {"account":"work"}')
    expect(label('<rollover-held reason="context" context_pct="67">\nx\n</rollover-held>')).toBe('chat.notice_rollover_held undefined')
    expect(label('<child-stopped child="ses_c" title="parser">\nx\n</child-stopped>')).toBe('chat.notice_child_stopped {"title":"parser"}')
    expect(label('<child-usage child="ses_c" title="parser" used_pct="0.52" step="1">\nx\n</child-usage>')).toBe('chat.notice_child_usage {"title":"parser","pct":"0.52"}')
    expect(label('<peer-outbox event="expired" to="home:ses_b">\nx\n</peer-outbox>')).toBe('chat.notice_peer_outbox {"to":"home:ses_b"}')
  })
})

describe('parseInterrupt', () => {
  it('reads the mark of an interrupted turn, with whether a tool was running', () => {
    expect(parseInterrupt('[Request interrupted by user]')).toEqual({ duringTool: false })
    expect(parseInterrupt('  [Request interrupted by user for tool use]\n')).toEqual({ duringTool: true })
  })

  it('leaves words that only hold the mark, and what is no text, alone', () => {
    for (const text of ['why does it say [Request interrupted by user]?', '[Request interrupted]', '', null]) {
      expect(parseInterrupt(text)).toBeNull()
    }
  })

  it('is not a message of the operator', () => {
    expect(isClientMessage('[Request interrupted by user]')).toBe(true)
  })
})

describe('noticeSentence', () => {
  const t = (key, params) => `${key} ${JSON.stringify(params)}`
  const sentence = (text) => noticeSentence(parseClientNotice(`${CLIENT_NOTICE_OPENING}\n${text}`), t)

  it('says a held rollover in one line from the attributes of its block', () => {
    expect(sentence('<rollover-held reason="context" context_pct="40" line="40" commands="2">\nwords for the agent\n</rollover-held>'))
      .toBe('chat.notice_rollover_held_body {"pct":"40","count":"2"}')
  })

  it('counts the commands a notice without the number lists, and shows none listed as unknown', () => {
    const listed = 'commands in the background:\n- pid 4242, running 1h48m: bash r94.sh\n- pid 4243, running 5m: task ci\nEnding them is yours.'
    expect(sentence(`<rollover-held reason="context" context_pct="40" line="40">\n${listed}\n</rollover-held>`))
      .toBe('chat.notice_rollover_held_body {"pct":"40","count":"2"}')
    expect(sentence('<rollover-held reason="context" context_pct="40" line="40">\nx\n</rollover-held>'))
      .toBe('chat.notice_rollover_held_body {"pct":"40","count":"?"}')
  })

  it('leaves every other notice to its own words', () => {
    expect(sentence('<limit-resume account="work">\nx\n</limit-resume>')).toBeNull()
  })
})
