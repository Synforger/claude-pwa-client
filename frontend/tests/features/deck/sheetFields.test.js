import { afterAll, beforeAll, describe, it, expect, vi } from 'vitest'
import { eventFields, whenText } from '../../../src/features/deck/eventFields.js'
import { pathText, sheetFields } from '../../../src/features/deck/sheetFields.js'
import { TIER_DECK, row } from './sampleBoard.js'

// The time of this machine is Japan's, so that a time the backend gives in UTC is read as it would be on the operator's.
beforeAll(() => vi.stubEnv('TZ', 'Asia/Tokyo'))
afterAll(() => vi.unstubAllEnvs())
// The year of a time is compared with the day it is read on.
beforeAll(() => vi.useFakeTimers({ toFake: ['Date'], now: NOW }))
afterAll(() => vi.useRealTimers())
const TODAY = '2026-12-19'
const NOW = new Date('2026-12-19T03:00:00Z')

// A word is its key, with the values after it, so that what is asked of the dictionary can be read.
const t = (key, values) => (values ? `${key}${JSON.stringify(values)}` : key)
const rows = [
  row(1, 'goal', null, 1, 'Goal'),
  row(2, 'project', 1, 1, 'Project'),
  row(3, 'task', 2, 1, 'Task', {
    description: 'what it is', done_condition: 'when it is so', waiting_on: 'Sato', wait_condition: 'the reply', recommendation: 'go', candidates: ['go', 'stop'],
    estimate_head_pct: 0.3, estimate_hours: 2, actual_head_pct: 0.1, due: '2026-12-20', deadline: '2026-12-25', deadline_with: 'the customer', labels: ['backend'],
    owner: TIER_DECK, assignee: 'operator', marks: ['date_soon'],
  }),
  row(4, 'task', 2, 2, 'Other'),
]
const byId = new Map(rows.map((entry) => [entry.id, entry]))
const fieldsOf = (item, links = []) => Object.fromEntries(sheetFields(item, { t, today: TODAY, byId, links, advice: {}, withAgent: false }).map(({ key, lines }) => [key, lines]))

describe('the fields of the sheet of a row', () => {
  it('has a place for every field A16 names, in the order they are read, whether or not the row has a value', () => {
    const keys = sheetFields(rows[3], { t, today: TODAY, byId, links: [], advice: {}, withAgent: false }).map(({ key }) => key)
    expect(keys.slice(0, 26)).toEqual([
      'path', 'description', 'purpose', 'origin', 'for_whom', 'done_condition', 'deliverable', 'done_evidence', 'wait', 'next_check', 'next_step', 'conclusion', 'recommendation', 'candidates', 'answer',
      'estimate', 'actual', 'start_planned', 'start_actual', 'due', 'due_kind', 'deadline', 'dependency', 'labels', 'owner', 'assignee',
    ])
    expect(fieldsOf(rows[3]).description).toEqual([])
  })

  it('writes what the row holds', () => {
    const fields = fieldsOf(rows[2])
    expect(fields.path).toEqual(['Goal › Project'])
    expect(fields.description).toEqual(['what it is'])
    expect(fields.wait).toEqual(['Sato', 'the reply'])
    expect(fields.candidates).toEqual(['go', 'stop'])
    expect(fields.estimate).toEqual(['deck.sheet_amount_head{"value":"0.30%"} · 2h'])
    expect(fields.due).toEqual(['12/20'])
    expect(fields.deadline).toEqual(['deck.sheet_deadline_with{"date":"12/25","who":"the customer"}'])
    expect(fields.labels).toEqual(['#backend'])
    expect(fields.assignee).toEqual(['deck.assignee_operator'])
    expect(fields.owner).toEqual(['AP / Deck'])
    expect(fields.marks).toEqual(['deck.mark_date_soon'])
    expect(fields.work_path).toEqual([])
    expect(fieldsOf({ ...rows[2], work_path: 'tiers/AP/work/3-task/' }).work_path).toEqual(['tiers/AP/work/3-task/'])
    expect(fields.question_due).toEqual([])
    expect(fieldsOf({ ...rows[2], question_due: '2026-12-22' }).question_due).toHaveLength(1)
  })

  it('says how sure the due day is, the day a waiting row is looked at next, and when the state was written', () => {
    const waiting = { ...rows[2], state: 'waiting', next_check: '2026-12-23', state_at: '2026-12-19T10:21:11+00:00' }
    expect(fieldsOf(waiting).next_check).toEqual(['12/23'])
    expect(fieldsOf(waiting).state_at).toHaveLength(1)
    expect(fieldsOf(rows[3]).next_check).toEqual([])
    expect(fieldsOf(rows[3]).state_at).toEqual([])
    expect(fieldsOf({ ...rows[2], due_kind: 'estimate' }).due_kind).toEqual(['deck.due_kind_estimate'])
    const follows = (due_follow) => fieldsOf({ ...rows[2], due_kind: 'sure', due_follow }).due_kind
    expect(follows({ kind: 'deadline', target: '2', title: 'Project' })).toEqual(['deck.due_follows_deadline{"title":"Project"}'])
    expect(follows({ kind: 'operator', target: null, title: null })).toEqual(['deck.due_follows_operator{"title":""}'])
    expect(follows({ kind: 'after', target: '9', title: null })).toEqual(['deck.due_follows_after{"title":"#9"}'])
    expect(fieldsOf({ ...rows[2], due: null, due_kind: null }).due_kind).toEqual([])
    expect(fieldsOf(rows[2]).due_kind).toEqual([])
  })

  it('writes the time of the row in the time of this machine as the record does (a UTC value as Japan\'s, the year only for another year), and a day as the list does', () => {
    const made = row(5, 'task', 2, 3, 'Made', { created_at: '2026-12-01T09:09:00+00:00', updated_at: '2026-12-19T10:21:11+00:00', done_at: '2025-12-30T20:00:00+00:00', start_planned: '2025-12-30' })
    const fields = fieldsOf(made)
    expect(fields.created_at).toEqual(['12/1 18:09'])
    expect(fields.updated_at).toEqual(['12/19 19:21'])
    expect(fields.done_at).toEqual(['2025/12/31 05:00'])
    expect(fields.start_planned).toEqual(['2025/12/30'])
  })

  it('names what a row needs first and what waits for it, from the lines between the rows', () => {
    const links = [{ kind: 'depends', item_id: 3, other_id: 4 }, { kind: 'depends', item_id: 4, other_id: 3 }, { kind: 'related', item_id: 3, other_id: 4 }]
    expect(fieldsOf(rows[2], links).dependency).toEqual(['deck.sheet_depends_on{"title":"Other"}', 'deck.sheet_depended_by{"title":"Other"}'])
  })

  it('reads the path from the rows above, and stops at a row with none above it', () => {
    expect(pathText(rows[0], byId)).toBe('')
    expect(pathText(rows[3], byId)).toBe('Goal › Project')
  })
})

describe('the fields of the sheet of an event', () => {
  const event = { id: 'e1', book: 'company', color: '#112233', title: 'Weekly', start: '2026-12-21T10:00:00+09:00', end: '2026-12-21T11:30:00+09:00', all_day: false }

  it('gives everything the calendar read gave, and none where it gave nothing', () => {
    const fields = Object.fromEntries(eventFields(event, { t, bookName: (book) => `book:${book}` }).map(({ key, lines }) => [key, lines]))
    expect(fields).toMatchObject({ event_title: ['Weekly'], event_book: ['book:company'], event_color: ['#112233'], event_id: ['e1'], event_all_day: ['deck.sheet_no'] })
    expect(eventFields({ ...event, title: '', color: null, book: undefined }, { t, bookName: String }).filter(({ lines }) => lines.length === 0).map(({ key }) => key))
      .toEqual(['event_title', 'event_location', 'event_meeting', 'event_description', 'event_guests', 'event_organizer', 'event_attachments', 'event_calendar_name', 'event_link',
        'event_book', 'event_color'])
  })

  it('reads what a person reads above what is for the machine', () => {
    expect(eventFields(event, { t, bookName: String }).map(({ key }) => key)).toEqual(['event_title', 'event_when', 'event_all_day', 'event_location', 'event_meeting',
      'event_description', 'event_guests', 'event_organizer', 'event_attachments', 'event_calendar_name', 'event_link', 'event_book', 'event_color', 'event_id'])
  })

  it('gives the place, the description by its lines, the guests by name with their answer, the organizer, the attachments, the calendar and the links', () => {
    const body = {
      location: 'Room 4', description: 'One\n\nThree', calendar_name: 'Work', html_link: 'https://www.google.com/calendar/event?eid=x',
      meeting_url: 'https://meet.google.com/aaa', organizer: { name: null, email: 'cy@x' },
      attachments: [{ title: 'Slides', url: 'https://drive.google.com/file/d/1/view' }, { title: 'Bad', url: 'javascript:alert(1)' }],
      guests: [{ name: 'Aki', email: 'a@x', response: 'accepted' }, { name: 'Bo', email: 'b@x', response: 'declined' }, { name: null, email: 'c@x', response: 'tentative' },
        { name: 'Di', email: 'd@x', response: 'needsAction' }, { name: null, email: null, response: null }],
    }
    const fields = Object.fromEntries(eventFields({ ...event, ...body }, { t, bookName: String }).map((field) => [field.key, field]))
    expect(fields.event_location.lines).toEqual(['Room 4'])
    expect(fields.event_description).toMatchObject({ lines: ['One', '', 'Three'], scroll: true })
    expect(fields.event_guests.lines).toEqual(['Aki (deck.sheet_guest_accepted)', 'Bo (deck.sheet_guest_declined)', 'c@x (deck.sheet_guest_tentative)', 'Di'])
    expect(fields.event_organizer.lines).toEqual(['cy@x'])
    expect(fields.event_calendar_name.lines).toEqual(['Work'])
    expect(fields.event_link.lines).toEqual([{ text: 'deck.sheet_event_open', href: body.html_link }])
    expect(fields.event_meeting.lines).toEqual([{ text: 'deck.sheet_event_join', href: body.meeting_url }])
    expect(fields.event_attachments.lines).toEqual([{ text: 'Slides', href: 'https://drive.google.com/file/d/1/view' }])
  })

  it('opens a link only when it is a web address', () => {
    const lines = (key, change) => eventFields({ ...event, ...change }, { t, bookName: String }).find((field) => field.key === key).lines
    expect(lines('event_link', { html_link: 'javascript:alert(1)' })).toEqual([])
    expect(lines('event_link', { html_link: null })).toEqual([])
    expect(lines('event_meeting', { meeting_url: 'http://meet.example.com/a' })).toEqual([])
  })

  it('writes the time of one day, of two days, and the days of a whole-day event (whose end is the day after the last)', () => {
    expect(whenText(event, NOW)).toBe('12/21 10:00 – 11:30')
    expect(whenText(event, new Date('2027-01-05T00:00:00Z'))).toBe('2026/12/21 10:00 – 11:30')
    expect(whenText({ ...event, end: '2026-12-22T01:00:00+09:00', start: '2026-12-21T20:00:00+09:00' }, NOW)).toBe('12/21 20:00 – 12/22 01:00')
    expect(whenText({ start: '2026-12-21', end: '2026-12-22', all_day: true }, NOW)).toBe('12/21')
    expect(whenText({ start: '2026-12-21', end: '2026-12-24', all_day: true }, NOW)).toBe('12/21 – 12/23')
  })
})

describe('the estimate of a row that has an estimate below it', () => {
  const book = [row(2, 'project', 1, 1, 'Project', { estimate_hours: 4 }), row(3, 'task', 2, 1, 'Below', { estimate_hours: 4 }), row(4, 'task', 2, 2, 'Bare')]
  const estimateOf = (item) => sheetFields(item, { t, today: TODAY, byId: new Map(book.map((entry) => [entry.id, entry])), links: [], advice: {}, withAgent: false })
    .find((field) => field.key === 'estimate').lines

  it('says that it is the sum of the rows below it, beside the number', () => {
    const lines = estimateOf(book[0])
    expect(lines).toHaveLength(2)
    expect(lines[1]).toBe('deck.sheet_estimate_summed')
  })

  it('says nothing of the kind for a row with no estimate below it', () => {
    expect(estimateOf(book[1])).toHaveLength(1)
    expect(estimateOf(book[2])).toEqual([])
  })
})

describe('the why of a row on its sheet', () => {
  const asked = (why, extra = {}) => fieldsOf(row(9, 'task', 2, 3, 'Asked', { ...extra, why: { origin: null, purpose: null, for_whom: null, from_above: [], for_whom_is_operator: false, ...why } }))

  it('gives the origin as a link when it is an address, the conversation link with its time, and as a plain line when it is no address', () => {
    expect(asked({ origin: 'https://meet.example/notes/1' }).origin).toEqual([{ text: 'https://meet.example/notes/1', href: 'https://meet.example/notes/1', external: true }])
    expect(asked({ origin: '/?ses=ses_a&at=2026-12-20T18%3A36%3A00%2B00%3A00' }).origin).toEqual([{ text: 'deck.origin_conversation_at{"time":"12/21 03:36"}', href: '/?ses=ses_a&at=2026-12-20T18%3A36%3A00%2B00%3A00', external: false }])
    expect(asked({ origin: 'the minutes of the Monday meeting' }).origin).toEqual(['the minutes of the Monday meeting'])
    expect(asked({}).origin).toEqual([])
  })

  it('marks the purpose, the origin and whom it is for that are the row above\'s, and names the operator for a book of their own that names no one', () => {
    const above = asked({ purpose: 'so the team can look it up', origin: 'https://meet.example/notes/1', for_whom: 'the lead', from_above: ['purpose', 'origin', 'for_whom'] })
    expect(above.purpose).toEqual(['so the team can look it up deck.from_above'])
    expect(above.for_whom).toEqual(['the lead deck.from_above'])
    expect(above.origin).toEqual([{ text: 'https://meet.example/notes/1 deck.from_above', href: 'https://meet.example/notes/1', external: true }])
    expect(asked({ for_whom_is_operator: true }).for_whom).toEqual(['deck.assignee_operator'])
    expect(asked({ purpose: 'its own', from_above: [] }).purpose).toEqual(['its own'])
  })
})
