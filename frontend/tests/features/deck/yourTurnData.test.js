import { describe, it, expect } from 'vitest'
import { DO, EMPTY_TURN, QUESTION as QUESTION_KIND, booksToRead, entryKey, kindOf, mergeRead, moveToAnswered, newsKey, peersOf, takeDone, takeNews } from '../../../src/features/deck/yourTurnData.js'
import { PEER_DECISION, PEER_QUESTION } from './samplePeers.js'
import { ANSWERED, DECISION, LOOSE, OPEN_TALK, PROPOSAL, QUESTION, SAMPLE_RESPONSE, answeredVersionOf } from './sampleYourTurn.js'

const inBook = (entry, book) => ({ ...entry, item: { ...entry.item, book } })
// An open row with the key the backend gives it: [blocked, no deadline within 3 days, rank in its book, due, book, id].
const keyed = (entry, book, key) => ({ ...inBook(entry, book), order_key: key })
const ids = (turn) => turn.open.map((entry) => `${entry.item.book}:${entry.item.id}`)

describe('mergeRead', () => {
  it('takes a read of every book as the whole picture, the open rows by their order key', () => {
    const turn = mergeRead(EMPTY_TURN, null, SAMPLE_RESPONSE)
    expect(turn.open.map((entry) => entry.item.id)).toEqual([13, 19])
    expect(turn.answered.map((entry) => entry.item.id)).toEqual([14])
    expect(turn.proposals.map((bundle) => bundle.id)).toEqual([4])
  })

  it('replaces only the books that were read again, and keeps the rows of the others', () => {
    const company = inBook(DECISION, 'company')
    const first = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [QUESTION, company] })
    const second = mergeRead(first, ['company'], { ...SAMPLE_RESPONSE, open: [], answered: [], proposals: [] })
    expect(second.open.map((entry) => entry.item.book)).toEqual(['personal'])
    expect(second.answered).toHaveLength(1)
  })

  it('puts the open rows by their order key, not by due day: a blocked row of one book is below an unblocked row of another', () => {
    const blockedFirstInItsBook = keyed(QUESTION, 'alpha', [1, 1, 0, '2026-12-01', 'alpha', 13])
    const freeSecondInItsBook = keyed(DECISION, 'beta', [0, 1, 1, '2026-12-30', 'beta', 19])
    const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [blockedFirstInItsBook, freeSecondInItsBook] })
    expect(ids(turn)).toEqual(['beta:19', 'alpha:13'])
  })

  it('puts a deadline within 3 days above the hand order, and the rows of one book in their rank', () => {
    const urgent = keyed(OPEN_TALK, 'beta', [0, 0, 5, '2026-12-14', 'beta', 23])
    const first = keyed(QUESTION, 'alpha', [0, 1, 0, '2026-12-20', 'alpha', 13])
    const second = keyed(DECISION, 'alpha', [0, 1, 1, '2026-12-10', 'alpha', 19])
    const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [second, first, urgent] })
    expect(ids(turn)).toEqual(['beta:23', 'alpha:13', 'alpha:19'])
  })

  it('keeps the order when only some books are read again, with the rows kept of the others', () => {
    const alpha = [keyed(QUESTION, 'alpha', [0, 1, 0, '2026-12-20', 'alpha', 13]), keyed(DECISION, 'alpha', [0, 1, 2, '2026-12-21', 'alpha', 19])]
    const beta = [keyed(OPEN_TALK, 'beta', [0, 1, 1, '2026-12-10', 'beta', 23])]
    const first = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [...alpha, ...beta] })
    expect(ids(first)).toEqual(['alpha:13', 'beta:23', 'alpha:19'])
    const betaNowUrgent = [keyed(OPEN_TALK, 'beta', [0, 0, 1, '2026-12-10', 'beta', 23])]
    const second = mergeRead(first, ['beta'], { ...SAMPLE_RESPONSE, open: betaNowUrgent })
    expect(ids(second)).toEqual(['beta:23', 'alpha:13', 'alpha:19'])
    const betaBlocked = [keyed(OPEN_TALK, 'beta', [1, 1, 1, '2026-12-10', 'beta', 23])]
    expect(ids(mergeRead(second, ['beta'], { ...SAMPLE_RESPONSE, open: betaBlocked }))).toEqual(['alpha:13', 'alpha:19', 'beta:23'])
  })

  it('puts a row with no due day after the ones of its rank and the newest answer first', () => {
    const later = { ...ANSWERED, item: { ...ANSWERED.item, id: 30, updated_at: '2026-12-12T09:00:00+09:00' } }
    const noDue = { ...QUESTION, item: { ...QUESTION.item, id: 40, due: null }, order_key: [0, 1, 2, '9999-12-31', 'personal', 40] }
    const sameRankDated = { ...DECISION, order_key: [0, 1, 2, '2026-12-15', 'personal', 19] }
    const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [noDue, sameRankDated, QUESTION], answered: [ANSWERED, later] })
    expect(turn.open.map((entry) => entry.item.id)).toEqual([13, 19, 40])
    expect(turn.answered.map((entry) => entry.item.id)).toEqual([30, 14])
  })

  it('drops an entry that has no way, so a malformed row cannot fall the screen', () => {
    const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [{ item: QUESTION.item }, DECISION] })
    expect(turn.open.map((entry) => entry.item.id)).toEqual([19])
  })

  it('drops an open entry that has no order key, as it cannot be put in the order', () => {
    const { order_key: dropped, ...withoutKey } = QUESTION
    expect(dropped).toBeDefined()
    expect(mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [withoutKey, DECISION] }).open.map((entry) => entry.item.id)).toEqual([19])
  })
})

describe('moveToAnswered', () => {
  const turn = mergeRead(EMPTY_TURN, null, SAMPLE_RESPONSE)

  it('moves the row out of the open ones to the top of the answered ones, with its way and its answer', () => {
    const moved = moveToAnswered(turn, answeredVersionOf(QUESTION, 'Under the boundary'))
    expect(moved.open.map((entry) => entry.item.id)).toEqual([19])
    expect(moved.answered.map((entry) => entry.item.id)).toEqual([13, 14])
    expect(moved.answered[0].item.answer).toBe('Under the boundary')
    expect(moved.answered[0].path).toEqual(QUESTION.path)
  })

  it('leaves the picture as it is for a row that is not open', () => {
    expect(moveToAnswered(turn, answeredVersionOf(ANSWERED, 'items'))).toBe(turn)
  })
})

describe('the proposals of a read', () => {
  const other = { ...PROPOSAL, id: 7, book: 'company', created_at: '2026-12-11T08:00:00+09:00' }

  it('stand oldest first across the books, the bundle of no proposal among them by its first row', () => {
    const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, proposals: [PROPOSAL, LOOSE, other] })
    expect(turn.proposals.map((bundle) => `${bundle.book}:${bundle.id}`)).toEqual(['company:7', 'personal:null', 'personal:4'])
  })

  it('are replaced only for the books that were read again', () => {
    const first = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, proposals: [PROPOSAL, other] })
    const second = mergeRead(first, ['company'], { ...SAMPLE_RESPONSE, open: [], answered: [], proposals: [] })
    expect(second.proposals.map((bundle) => bundle.id)).toEqual([4])
  })

  it('leave out a bundle that cannot be read, so that a newer backend cannot fall the screen', () => {
    const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, proposals: [null, { book: 'personal' }, PROPOSAL] })
    expect(turn.proposals.map((bundle) => bundle.id)).toEqual([4])
  })
})

describe('booksToRead', () => {
  it('names the books whose number differs from the one read, and the ones not read yet', () => {
    expect(booksToRead({ personal: 3, company: 7, new: 1 }, { personal: 3, company: 6 })).toEqual(['company', 'new'])
    expect(booksToRead({ personal: 3 }, { personal: 3 })).toEqual([])
  })
})

describe('the other machine\'s rows', () => {
  const withPeer = { ...SAMPLE_RESPONSE, open: [QUESTION, PEER_QUESTION, DECISION, PEER_DECISION] }

  it('stand in the one order by their key, where the machine at the end of the key only settles a tie', () => {
    const turn = mergeRead(EMPTY_TURN, null, withPeer)
    expect(turn.open.map((entry) => `${entry.item.machine ?? '-'}:${entry.item.id}`)).toEqual(['-:13', 'home:77', '-:19', 'home:78'])
  })

  it('are told apart from this machine\'s rows of the same book and number by the machine', () => {
    const same = { ...PEER_QUESTION, item: { ...PEER_QUESTION.item, id: QUESTION.item.id } }
    expect(entryKey(same)).not.toBe(entryKey(QUESTION))
    expect(mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [QUESTION, same] }).open).toHaveLength(2)
  })

  it('tell the looks of the same book and number apart by the machine too', () => {
    const mine = { item: { book: 'personal', id: 5 }, event_id: 9, path: [] }
    const theirs = { item: { book: 'personal', id: 5, machine: 'home' }, event_id: 9, path: [] }
    expect(newsKey(mine)).not.toBe(newsKey(theirs))
  })

  it('are all replaced by the next read, even one of a book of this machine only, and not kept when the machine no longer gives them', () => {
    const first = mergeRead(EMPTY_TURN, null, withPeer)
    const next = mergeRead(first, ['personal'], { ...SAMPLE_RESPONSE, open: [QUESTION] })
    expect(next.open.map((entry) => entry.item.machine ?? null)).toEqual([null])
  })

  it('are not moved to the answered ones by the operator\'s answer to a row of this machine with the same number', () => {
    const same = { ...PEER_QUESTION, item: { ...PEER_QUESTION.item, id: QUESTION.item.id } }
    const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [QUESTION, same] })
    const moved = moveToAnswered(turn, answeredVersionOf(QUESTION, 'yes'))
    expect(moved.open.map((entry) => entry.item.machine)).toEqual(['home'])
  })
})

describe('peersOf', () => {
  it('reads the machines named and why one gave no picture, and nothing from an answer that does not say', () => {
    expect(peersOf({ peer_machines: ['home'], peer_down: { home: { reason: 'asleep', last_seen: null } } }))
      .toEqual({ machines: ['home'], down: { home: { reason: 'asleep', last_seen: null } } })
    expect(peersOf({})).toEqual({ machines: [], down: {} })
    expect(peersOf({ peer_machines: 'home', peer_down: [1] })).toEqual({ machines: [], down: {} })
    expect(peersOf({ peer_machines: ['home'], peer_down: { home: 3 } })).toEqual({ machines: ['home'], down: {} })
  })

  it('tells a machine whose book was left out of a read by the line of that machine, and lets `peer_down` say it first', () => {
    const left = { book: 'personal', machine: 'home', why: 'asleep', last_seen: '2026-12-23T01:00:00Z' }
    expect(peersOf({ peer_machines: ['home'], unreachable_books: [left] })).toEqual({ machines: ['home'], down: { home: { reason: 'asleep', last_seen: '2026-12-23T01:00:00Z' } } })
    expect(peersOf({ peer_machines: ['home'], peer_down: { home: { reason: 'backend_stopped', last_seen: null } }, unreachable_books: [left] }).down.home.reason).toBe('backend_stopped')
    expect(peersOf({ unreachable_books: [{ book: 'personal' }, null, 'x', { machine: 'home', why: 3 }] })).toEqual({ machines: [], down: {} })
    expect(peersOf({ unreachable_books: [{ ...left, why: 'not_given', last_seen: null }] }).down).toEqual({ home: { reason: 'not_given', last_seen: null } })
  })
})

const NEWS_LINE = (book, eventId, extra = {}) => ({ event_id: eventId, at: `2026-12-1${eventId % 10}T08:00:00+09:00`, writer_id: 'tab-deck', item: { id: eventId, book, level: 'task', title: 'Asked for' }, ...extra })

describe('what a row asks and the news of a read', () => {
  it('reads the kind the backend says, and a row with none (a machine before the dos) as a question', () => {
    expect([kindOf({ kind: 'do' }), kindOf({ kind: 'question' }), kindOf({})]).toEqual([DO, QUESTION_KIND, QUESTION_KIND])
  })

  it('keeps the news of the books not read again, replaces the news of the books read, and drops a line that is malformed', () => {
    const before = mergeRead(EMPTY_TURN, null, { open: [], answered: [], proposals: [], news: [NEWS_LINE('personal', 1), NEWS_LINE('company', 2)] })
    const after = mergeRead(before, ['personal'], { open: [], answered: [], proposals: [], news: [NEWS_LINE('personal', 3), { event_id: 4 }, { item: { book: 'personal' } }] })
    expect(new Set(after.news.map(newsKey))).toEqual(new Set([':personal:3', ':company:2']))
    expect(mergeRead(EMPTY_TURN, null, { open: [], answered: [], proposals: [] }).news).toEqual([])
  })

  it('takes a done do out of the open rows without putting it among the answered, and takes seen news out', () => {
    const turn = mergeRead(EMPTY_TURN, null, { open: [{ ...QUESTION, kind: 'do' }], answered: [], proposals: [], news: [NEWS_LINE('personal', 1), NEWS_LINE('personal', 2)] })
    const done = takeDone(turn, QUESTION.item)
    expect(done.open).toEqual([])
    expect(done.answered).toEqual([])
    expect(takeDone(done, QUESTION.item)).toBe(done)
    expect(takeNews(turn, [{ book: 'personal', eventId: 1 }]).news.map(newsKey)).toEqual([':personal:2'])
  })
})
