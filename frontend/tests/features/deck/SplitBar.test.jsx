// @vitest-environment jsdom
//
// The four choices every screen is split by (agent, machine, company or personal, tier): what the face of the task seat and the bar of the calendar offer, that each choice reaches the list, the kanban, the gantt and the
// calendar (the days of its tasks and its events), that a row of another machine is read here and opened there, and that what was chosen stays on the device.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn(), postReorder: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({
  default: ({ events }) => <span data-testid="deck-week-events">{events.map((event) => event.title).join(' / ')}</span>,
}))

import CalendarSeat from '../../../src/features/deck/CalendarSeat.jsx'
import TaskSeat from '../../../src/features/deck/TaskSeat.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { choose as chooseSeat, resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSplit, getSnapshot as getSplit, resetSplit } from '../../../src/features/deck/splitState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { LS_DECK_SPLIT } from '../../../src/_common/constants.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE, TIER_DECK, row } from './sampleBoard.js'
import { ITEMS_WITH_PEER, MACHINE, PEER_URL } from './samplePeers.js'

const COMPANY_TIER = 'company_agent:tiers/Guard'
const COMPANY_BOOK = {
  name: 'company', kind: 'company', links: [], health_advice: {}, obstacles: {}, working_children: {},
  items: [
    row(31, 'goal', null, 1, 'Company goal', { book: 'company' }),
    row(32, 'project', 31, 1, 'Company project', { book: 'company', owner: COMPANY_TIER }),
    row(33, 'task', 32, 1, 'Guard task', { book: 'company', assignee: COMPANY_TIER, due: '2026-12-14' }),
  ],
}
// a row that the tier AP itself holds (the sample's rows are held by the tiers below AP)
const AP_TASK = row(40, 'task', 2, 7, 'AP task', { assignee: 'agent_a:tiers/AP', due: '2026-12-14' })
const ITEMS = { ...ITEMS_WITH_PEER, books: [{ ...ITEMS_RESPONSE.books[0], kind: 'personal', items: [...ITEMS_RESPONSE.books[0].items, AP_TASK] }, COMPANY_BOOK] }
const CALENDAR = {
  ...CALENDAR_RESPONSE,
  events: [...CALENDAR_RESPONSE.events, { id: 'c1', book: 'company', color: null, title: 'Board meeting', start: '2026-12-16T10:00:00+09:00', end: '2026-12-16T11:00:00+09:00', all_day: false }],
  books: [{ book: 'personal', unread_calendars: 0, error: null }, { book: 'company', unread_calendars: 0, error: null }],
}

// An in-memory stand-in for the device's storage, which jsdom does not give here.
function makeLocalStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', makeLocalStorage())
  api.fetchItems.mockResolvedValue(ITEMS)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchCalendar.mockResolvedValue(CALENDAR)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); setSessions([]) })
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

const AGENT = 'deck-task-split-agent'
const MACHINE_CHOICE = 'deck-task-split-machine'
const KIND = 'deck-task-split-kind'
const TIER = 'deck-task-split-tier'
const pick = (testId, value) => fireEvent.change(screen.getByTestId(testId), { target: { value } })
const labels = (testId) => [...screen.getByTestId(testId).querySelectorAll('option')].map((node) => node.textContent)
const values = (testId) => [...screen.getByTestId(testId).querySelectorAll('option')].map((node) => node.value)

const shown = {
  // the books the rows of the table are of, each once, in the order of the rows (the table does not name them: a book is not a division the operator reads)
  books: () => [...new Set(screen.queryAllByTestId('deck-table-row').map((node) => node.dataset.book))],
  kanban: () => screen.queryAllByTestId('deck-kanban-title').map((node) => node.textContent),
  gantt: () => screen.queryAllByTestId('deck-gantt-row').filter((node) => node.getAttribute('data-kind') === 'task').map((node) => node.querySelector('.deck-table-title-button').textContent),
}

// The four choices stand in the face of the "Display ▾" button of the task seat, which is opened here; the seat is put on the table, which the rows below are read from.
async function showAgain() {
  render(<TaskSeat />)
  await screen.findAllByTestId('deck-table-section')
  fireEvent.click(screen.getByTestId('deck-task-display'))
}

async function show(view = 'table') {
  act(() => chooseSeat({ taskView: 'table' }))
  await showAgain()
  if (view !== 'table') {
    fireEvent.click(screen.getByTestId(`deck-task-view-${view}`))
    await screen.findByTestId({ kanban: 'deck-kanban-board', gantt: 'deck-gantt-chart' }[view])
  }
}

describe('what the bar offers', () => {
  it('is four choices, each with "All", in the order agent, machine, books, tier: the agents by their names, the machines (this one and each other), the books (company, personal) and the tiers ("and below", and "only" for a tier with tiers below it)', async () => {
    await show()
    expect([...screen.getByTestId('deck-task-split').querySelectorAll('select')].map((node) => node.dataset.testid)).toEqual([AGENT, MACHINE_CHOICE, KIND, TIER])
    expect(labels(AGENT)).toEqual(['All', 'Alpha', 'Gamma'])
    expect(labels(MACHINE_CHOICE)).toEqual(['All', 'This machine', MACHINE])
    expect(labels(KIND)).toEqual(['All', 'Company', 'Personal'])
    expect(screen.getByTestId('deck-view-split-part').querySelector('strong').textContent).toBe('Filters (4)')
    // two agents hold rows, so a tier's name has its agent's name (never its id) in front and each agent's own folder is a choice
    expect(labels(TIER)).toEqual([
      'All', 'Alpha and below', 'Alpha only', 'Alpha · AP and below', 'Alpha · AP only', 'Alpha · AP / Client and below', 'Alpha · AP / Deck and below',
      'Gamma and below', 'Gamma only', 'Gamma · Guard and below',
    ])
    for (const id of [AGENT, MACHINE_CHOICE, KIND, TIER]) expect(screen.getByTestId(id).value).toBe('all')
    expect(screen.getByTestId('deck-task-split').textContent).not.toMatch(/agent_a|agent_b|company_agent/)
  })

  it('offers only the chosen agent\'s tiers, and the rows of that agent only; every agent\'s again with "All"', async () => {
    await show()
    pick(AGENT, 'company_agent')
    expect(values(TIER)).toEqual(['all', `below:${COMPANY_TIER.replace(/tiers\/Guard$/, 'normal')}`, `only:${COMPANY_TIER.replace(/tiers\/Guard$/, 'normal')}`, `below:${COMPANY_TIER}`])
    expect(shown.books()).toEqual(['company'])
    expect(screen.getByTestId('deck-table-section').textContent).toContain('Guard task')
    // with an agent chosen, its tiers are named without it (it is said by the choice)
    expect(labels(TIER)).toContain('Guard and below')
    pick(AGENT, 'all')
    expect(values(TIER)).toContain(`below:${TIER_DECK}`)
  })

  it('shows "All" again for an agent no row stands under any more, and lets every row through', async () => {
    await show()
    pick(AGENT, 'company_agent')
    api.fetchItems.mockResolvedValue({ ...ITEMS, books: [ITEMS.books[0]] })
    cleanup()
    await showAgain()
    expect(screen.getByTestId(AGENT).value).toBe('all')
    expect(shown.books()).toEqual(['personal', `${MACHINE}/personal`])
  })

  it('offers the tiers of the rows the first two steps let through: the company\'s tier is not among the personal books\' tiers', async () => {
    await show()
    pick(KIND, 'personal')
    expect(values(TIER)).not.toContain(`below:${COMPANY_TIER}`)
    expect(values(TIER)).toContain(`below:${TIER_DECK}`)
    pick(KIND, 'company')
    expect(values(TIER)).toEqual(['all', `below:${COMPANY_TIER}`])
  })

  it('is the same bar over the calendar seat, with the same choice', async () => {
    render(<CalendarSeat />)
    expect(await screen.findByTestId('deck-calendar-split')).toBeTruthy()
    expect(labels('deck-calendar-split-machine')).toEqual(['All', 'This machine', MACHINE])
  })
})

describe('the machine and the kind', () => {
  it('"All" shows the books of this machine and then the other machine\'s', async () => {
    await show()
    expect(shown.books()).toEqual(['personal', 'company', `${MACHINE}/personal`])
  })

  it('cut the list: this machine only, the other machine only, the company\'s books only, the personal ones only (the other machine\'s are personal)', async () => {
    await show()
    pick(MACHINE_CHOICE, 'here')
    expect(shown.books()).toEqual(['personal', 'company'])
    pick(MACHINE_CHOICE, MACHINE)
    expect(shown.books()).toEqual([`${MACHINE}/personal`])
    pick(MACHINE_CHOICE, 'all')
    pick(KIND, 'company')
    expect(shown.books()).toEqual(['company'])
    pick(KIND, 'personal')
    expect(shown.books()).toEqual(['personal', `${MACHINE}/personal`])
    pick(MACHINE_CHOICE, MACHINE)
    pick(KIND, 'company')
    expect(screen.getByTestId('deck-table-none-shown')).toBeTruthy()
  })

  it('reach the kanban and the gantt, the other machine\'s rows among them', async () => {
    await show('kanban')
    expect(shown.kanban()).toEqual(expect.arrayContaining(['Tables and rules', 'Guard task', 'Home task']))
    pick(MACHINE_CHOICE, MACHINE)
    expect(shown.kanban()).toEqual(['Home task'])
    pick(MACHINE_CHOICE, 'all')
    pick(KIND, 'company')
    expect(shown.kanban()).toEqual(['Guard task'])
    fireEvent.click(screen.getByTestId('deck-task-view-gantt'))
    await screen.findByTestId('deck-gantt-chart')
    expect(shown.gantt()).toEqual(['Guard task'])
    pick(KIND, 'all')
    pick(MACHINE_CHOICE, MACHINE)
    expect(shown.gantt()).toEqual(['Home task'])
  })

  it('open a row of the other machine in that machine\'s client, in a new window, and never move it here', async () => {
    const opened = vi.spyOn(window, 'open').mockReturnValue(null)
    await show('kanban')
    pick(MACHINE_CHOICE, MACHINE)
    expect(screen.queryAllByTestId('deck-kanban-handle')).toEqual([])
    fireEvent.click(within(screen.getByTestId('deck-kanban-card')).getByTestId('deck-kanban-open'))
    expect(opened).toHaveBeenCalledWith(`${PEER_URL}/?deck=item&book=personal&id=503`, '_blank', 'noopener,noreferrer')
    opened.mockRestore()
  })
})

describe('the machine headings of the kanban', () => {
  it('stand over the cards of each machine, this one first, while every machine is chosen, and leave when one machine is', async () => {
    await show('kanban')
    expect(screen.getAllByTestId('deck-machine-heading').map((node) => node.textContent)).toEqual(['work', MACHINE])
    pick(MACHINE_CHOICE, 'here')
    expect(screen.queryAllByTestId('deck-machine-heading')).toHaveLength(0)
  })
})

describe('the tier', () => {
  it('"and below" takes the tier and the tiers below it, "only" the rows that tier itself holds', async () => {
    await show('kanban')
    pick(MACHINE_CHOICE, 'here')
    pick(KIND, 'personal')
    pick(TIER, 'below:agent_a:tiers/AP')
    expect(shown.kanban()).toEqual(expect.arrayContaining(['AP task', 'Tables and rules', 'Doors for the tabs']))
    pick(TIER, 'only:agent_a:tiers/AP')
    expect(shown.kanban()).toEqual(['AP task'])
    pick(TIER, `below:${TIER_DECK}`)
    expect(shown.kanban()).toContain('Tables and rules')
    expect(shown.kanban()).not.toContain('AP task')
  })
})

describe('the calendar', () => {
  const events = () => screen.getByTestId('deck-week-events').textContent

  it('cuts the events of the calendars by the book\'s kind and by the machine, and its tasks by the three steps; the tier leaves the events alone', async () => {
    render(<CalendarSeat />)
    await screen.findByTestId('deck-week-events')
    await vi.waitFor(() => expect(events()).toContain('Board meeting'))
    expect(events()).toContain('Review')
    pick('deck-calendar-split-kind', 'personal')
    await vi.waitFor(() => expect(events()).not.toContain('Board meeting'))
    expect(events()).toContain('Review')
    pick('deck-calendar-split-kind', 'company')
    await vi.waitFor(() => expect(events()).toContain('Board meeting'))
    expect(events()).not.toContain('Review')
    expect(events()).toContain('Guard task')
    pick('deck-calendar-split-kind', 'all')
    pick('deck-calendar-split-machine', MACHINE)
    await vi.waitFor(() => expect(events()).not.toContain('Board meeting'))
    expect(events()).toContain('Home task')
    expect(events()).not.toContain('Review')
    pick('deck-calendar-split-machine', 'all')
    pick('deck-calendar-split-tier', `below:${COMPANY_TIER}`)
    await vi.waitFor(() => expect(events()).not.toContain('Home task'))
    expect(events()).toContain('Board meeting')
    expect(events()).toContain('Review')
  })
})

describe('what is chosen', () => {
  it('is kept on the device and shared by all the screens: a bar opened again shows it, and so does the other seat', async () => {
    await show()
    pick(MACHINE_CHOICE, 'here')
    pick(KIND, 'company')
    pick(TIER, `below:${COMPANY_TIER}`)
    expect(JSON.parse(localStorage.getItem(LS_DECK_SPLIT))).toEqual({ agent: 'all', machine: 'here', kind: 'company', tier: `below:${COMPANY_TIER}` })
    cleanup()
    render(<CalendarSeat />)
    await screen.findByTestId('deck-calendar-split')
    expect(screen.getByTestId('deck-calendar-split-machine').value).toBe('here')
    expect(screen.getByTestId('deck-calendar-split-kind').value).toBe('company')
    expect(getSplit()).toEqual({ agent: 'all', machine: 'here', kind: 'company', tier: `below:${COMPANY_TIER}` })
  })

  it('shows "All" again for a machine or a tier that is gone, and lets every row through', async () => {
    await show()
    pick(MACHINE_CHOICE, MACHINE)
    api.fetchItems.mockResolvedValue({ ...ITEMS, machines: [{ ...ITEMS.machines[0], machine: 'spare' }], peer_machines: ['spare'] })
    cleanup()
    await showAgain()
    expect(screen.getByTestId(MACHINE_CHOICE).value).toBe('all')
    expect(shown.books()).toEqual(['personal', 'company', 'spare/personal'])
  })
})

// one machine with personal books only, and what a device that was used elsewhere may still hold
const ALONE = { ...ITEMS, books: [ITEMS.books[0]], machines: [], peer_machines: [], book_kinds: { personal: 'personal' } }
const KEPT = { agent: 'all', machine: MACHINE, kind: 'company', tier: 'all' }

describe('a screen with nothing to choose between', () => {
  // the store reads the device once, so the kept choice is put in through it
  const keep = () => act(() => chooseSplit(KEPT))
  beforeEach(() => api.fetchItems.mockResolvedValue(ALONE))
  afterEach(() => act(() => resetSplit()))

  it('has neither the machine nor the books choice, nor the order of the machines in the face', async () => {
    await show()
    expect([...screen.getByTestId('deck-task-split').querySelectorAll('select')].map((node) => node.dataset.testid)).toEqual([AGENT, TIER])
    expect(screen.getByTestId('deck-view-split-part').querySelector('strong').textContent).toBe('Filters (2)')
    expect(screen.queryByTestId('deck-view-machine-order-part')).toBeNull()
  })

  it('reads a kept machine and kind as "All" on the table, the kanban, the gantt and the calendar, and leaves them on the device', async () => {
    keep()
    await show()
    expect(shown.books()).toEqual(['personal'])
    fireEvent.click(screen.getByTestId('deck-task-view-kanban'))
    await screen.findByTestId('deck-kanban-board')
    expect(shown.kanban()).toContain('Tables and rules')
    fireEvent.click(screen.getByTestId('deck-task-view-gantt'))
    await screen.findByTestId('deck-gantt-chart')
    expect(shown.gantt().length).toBeGreaterThan(0)
    cleanup()
    render(<CalendarSeat />)
    await screen.findByTestId('deck-week-events')
    await vi.waitFor(() => expect(screen.getByTestId('deck-week-events').textContent).toContain('Review'))
    expect(screen.queryByTestId('deck-calendar-split-machine')).toBeNull()
    expect(screen.queryByTestId('deck-calendar-split-kind')).toBeNull()
    expect(JSON.parse(localStorage.getItem(LS_DECK_SPLIT))).toEqual(KEPT)
  })

  it('draws neither choice before the rows are read, so that they do not come and go', () => {
    api.fetchItems.mockReturnValue(new Promise(() => {}))
    render(<CalendarSeat />)
    expect(screen.getByTestId('deck-calendar-split-agent')).toBeTruthy()
    expect(screen.queryByTestId('deck-calendar-split-machine')).toBeNull()
    expect(screen.queryByTestId('deck-calendar-split-kind')).toBeNull()
  })

  it('keeps the books choice when a declared book is of the other kind though its machine gives none of its rows now', async () => {
    api.fetchItems.mockResolvedValue({ ...ALONE, books: [COMPANY_BOOK], peer_machines: [MACHINE], book_kinds: { company: 'company', personal: 'personal' } })
    await show()
    expect(labels(KIND)).toEqual(['All', 'Company', 'Personal'])
  })

  it('has the books choice when only the other machine\'s books are of the second kind', async () => {
    api.fetchItems.mockResolvedValue({ ...ITEMS, books: [COMPANY_BOOK], book_kinds: { company: 'company' } })
    await show()
    expect(labels(KIND)).toEqual(['All', 'Company', 'Personal'])
  })
})
