// @vitest-environment jsdom
//
// The sheet that comes over the screen when a row or an event is pressed: the fields the row holds (an empty one is left out), its record, an "Edit" that writes a field
// through the door of changes (and the state through the door of states), and the three ways to shut it. A press opens it from the list, the kanban, the gantt and a day of the grid.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchRecord: vi.fn(), postState: vi.fn(), patchItem: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import DeckSheet from '../../../src/features/deck/DeckSheet.jsx'
import GanttView from '../../../src/features/deck/GanttView.jsx'
import KanbanView from '../../../src/features/deck/KanbanView.jsx'
import RowsView from '../../../src/features/deck/table/RowsView.jsx'
import { useCurrentView } from '../../../src/features/deck/table/useCurrentView.js'
import { readTableView } from '../../../src/features/deck/table/viewShape.js'
import { applyBoardRead, resetBoard } from '../../../src/features/deck/boardState.js'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { pressEvent } from '../../../src/features/deck/eventPress.js'
import { resetListOrder } from '../../../src/features/deck/listOrderState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { closeSheet, openRowSheet } from '../../../src/features/deck/sheetState.js'
import en from '../../../src/i18n/en.json'
import { setSessions } from '../../../src/state/sessions.js'
import { OUTLOOK_RESPONSE, TIER_DECK, TODAY, row } from './sampleBoard.js'
import { expectButtonsZoom, keep, kept, percentOf, useDeviceStorage } from './zoomAssert.js'

const ROWS = [
  row(1, 'goal', null, 1, 'Ship Deck', { deadline: '2026-12-31', deadline_with: 'the customer', done_condition: 'Deck is used for real' }),
  row(2, 'project', 1, 1, 'Deck core', { owner: TIER_DECK }),
  row(3, 'task', 2, 1, 'Doors for the tabs', {
    state: 'doing', assignee: TIER_DECK, description: 'The doors a tab writes through', recommendation: 'ship it', candidates: ['ship it', 'wait'], estimate_hours: 2, labels: ['backend'],
    waiting_on: 'Sato', wait_condition: 'the reply comes', due: '2026-12-20', updated_at: '2026-12-19T10:00:00+09:00',
  }),
  row(4, 'task', 2, 2, 'Plain task'),
]
const RECORD = [
  { id: 1, at: '2026-12-10T09:00:00+09:00', writer_kind: 'tab', writer_id: TIER_DECK, kind: 'created', payload: { level: 'task', title: 'Doors for the tabs' } },
  { id: 2, at: '2026-12-11T10:30:00+09:00', writer_kind: 'tab', writer_id: TIER_DECK, kind: 'state_changed', payload: { from: 'todo', to: 'doing' } },
  { id: 3, at: '2026-12-12T11:00:00+09:00', writer_kind: 'human', writer_id: 'operator', kind: 'dates_changed', payload: { due: { from: '2026-12-18', to: '2026-12-20' } } },
]

function Rows() {
  return <RowsView view={useCurrentView()} />
}

const show = async () => {
  render(<DeckSheet />)
  await read()
}
const read = () => act(async () => applyBoardRead({ items: { today: TODAY, books: [{ name: 'personal', items: ROWS, links: [], health_advice: {} }] }, outlook: OUTLOOK_RESPONSE }))
const sheet = () => screen.getByTestId('deck-sheet')
const fieldOf = (name) => within(sheet()).getByTestId('deck-sheet-fields').querySelector(`[data-field="${name}"]`)

beforeEach(() => {
  api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items: ROWS, links: [], health_advice: {} }] })
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchRecord.mockResolvedValue({ ok: true, events: RECORD })
})

afterEach(() => {
  cleanup()
  act(() => { closeSheet(); resetBoard(); resetDeck(); resetSeats(); setSessions([]); resetListOrder() })
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

describe('the sheet of a row', () => {
  it('is opened by pressing the title of a row in the table, and shows the fields the row holds and leaves out the ones it does not', async () => {
    render(<><Rows /><DeckSheet /></>)
    await screen.findByTestId('deck-table-section')
    fireEvent.click(screen.getAllByTestId('deck-table-open').find((node) => node.textContent === 'Doors for the tabs'))
    expect(within(sheet()).getByTestId('deck-sheet-title').textContent).toBe('Doors for the tabs')
    expect(within(sheet()).getByTestId('deck-sheet-path').textContent).toContain('Ship Deck › Deck core')
    expect(fieldOf('description').textContent).toContain('The doors a tab writes through')
    expect(fieldOf('candidates').textContent).toContain('ship it')
    expect(fieldOf('wait').textContent).toContain('Sato')
    expect(fieldOf('labels').textContent).toContain('#backend')
    expect(fieldOf('due').textContent).toContain('12/20')
    expect(fieldOf('deliverable')).toBeNull()
    expect(fieldOf('purpose')).toBeNull()
  })

  it('writes the record of the row, newest first, one line for each thing that happened, and turns it round with the switch at its heading', async () => {
    await show()
    act(() => openRowSheet('personal', 3))
    const lines = await screen.findAllByTestId('deck-sheet-record-line')
    expect(api.fetchRecord).toHaveBeenCalledWith({ book: 'personal', id: 3 }, expect.anything())
    expect(lines).toHaveLength(3)
    expect(lines[2].textContent).toContain('Doors for the tabs')
    expect(lines[1].textContent).toMatch(/→/)
    expect(lines[0].textContent).toContain('2026-12-18')
    expect(lines[0].textContent).toContain('2026-12-20')
    const toggle = within(screen.getByTestId('deck-sheet-record')).getByTestId('deck-order-toggle')
    expect(toggle.textContent).toBe('Newest first ⇅')
    fireEvent.click(toggle)
    expect(toggle.textContent).toBe('Oldest first ⇅')
    const turned = screen.getAllByTestId('deck-sheet-record-line')
    expect(turned[0].textContent).toContain('Doors for the tabs')
    expect(turned[2].textContent).toContain('2026-12-20')
  })

  it('puts the entries of the log.md of the row among the lines of the record, marked as the log\'s, the newest first', async () => {
    api.fetchRecord.mockResolvedValue({
      ok: true, events: RECORD,
      work_log: [{ at: '2026-12-19T09:00:00+09:00', what: 'made the door', decided: 'one file', next: 'test it', body: null }],
    })
    await show()
    act(() => openRowSheet('personal', 3))
    const lines = await screen.findAllByTestId('deck-sheet-record-line')
    const sources = lines.map((node) => node.dataset.source)
    expect(sources.filter((source) => source === 'log')).toHaveLength(1)
    const entry = lines.find((node) => node.dataset.source === 'log')
    expect(entry.textContent).toContain('made the door')
    expect(entry.textContent).toContain('one file')
    expect(entry.textContent).toContain('test it')
    expect(entry.querySelectorAll('[data-part]')).toHaveLength(3)
    expect(lines[0]).toBe(entry)
  })

  it('writes the work done on a row with no folder under its own heading, newest first, and leaves it to the log.md for a row that has a folder', async () => {
    const notes = [
      { at: '2026-12-19T10:00:00+09:00', writer_id: 'agent_a:tiers/AP/tiers/Deck', what: 'wrote the test', decided: null, next: 'run it' },
      { at: '2026-12-19T09:00:00+09:00', writer_id: 'agent_a:tiers/AP/tiers/Deck', what: 'read the code', decided: null, next: null },
    ]
    api.fetchRecord.mockResolvedValue({ ok: true, events: RECORD, work_log: [], notes })
    await show()
    act(() => openRowSheet('personal', 3))
    const written = await screen.findAllByTestId('deck-sheet-note')
    expect(written.map((node) => node.textContent)).toEqual([expect.stringContaining('wrote the test'), expect.stringContaining('read the code')])
    expect(written[0].textContent).toContain('run it')
    expect(screen.getByTestId('deck-sheet-notes').querySelectorAll('li')).toHaveLength(2)
    expect(screen.getAllByTestId('deck-sheet-record-line').every((node) => !node.textContent.includes('wrote the test'))).toBe(true)
  })

  it('says so when the record cannot be read, and when the row is not in the board', async () => {
    api.fetchRecord.mockRejectedValue(new DeckApiError('network', '', 0))
    await show()
    act(() => openRowSheet('personal', 4))
    expect(await screen.findByTestId('deck-sheet-record-failed')).toBeTruthy()
    act(() => openRowSheet('personal', 999))
    expect(screen.getByTestId('deck-sheet-missing')).toBeTruthy()
  })

  it('is shut by its cross, by a press outside it and by Escape, and Escape shuts only the sheet', async () => {
    await show()
    const shown = () => screen.queryByTestId('deck-sheet')
    for (const shut of [
      () => fireEvent.click(screen.getByTestId('deck-sheet-close')),
      () => fireEvent.click(screen.getByTestId('deck-sheet-overlay')),
      () => fireEvent.keyDown(document, { key: 'Escape' }),
    ]) {
      act(() => openRowSheet('personal', 3))
      expect(shown()).toBeTruthy()
      shut()
      expect(shown()).toBeNull()
    }
    act(() => openRowSheet('personal', 3))
    fireEvent.click(within(sheet()).getByTestId('deck-sheet-body'))
    expect(shown()).toBeTruthy()
  })
})

describe('editing in the sheet', () => {
  it('writes only the field that was changed, and shows the sheet again as it was read', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    await show()
    act(() => openRowSheet('personal', 3))
    fireEvent.click(screen.getByTestId('deck-sheet-edit-open'))
    expect(screen.getByTestId('deck-sheet-edit-description').value).toBe('The doors a tab writes through')
    fireEvent.change(screen.getByTestId('deck-sheet-edit-description'), { target: { value: 'The doors a tab and the screen write through' } })
    fireEvent.click(screen.getByTestId('deck-sheet-edit-save'))
    await waitFor(() => expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 3, changes: { description: 'The doors a tab and the screen write through' } }))
    await waitFor(() => expect(screen.queryByTestId('deck-sheet-edit')).toBeNull())
    expect(api.postState).not.toHaveBeenCalled()
  })

  it('moves the state through its own door, asks for the reason of a cancel, and stays on the form with the reasons of a refusal', async () => {
    api.postState.mockRejectedValue(new DeckApiError('deck_refused', 'refused', 400, ['dependency_open:7']))
    await show()
    act(() => openRowSheet('personal', 3))
    fireEvent.click(screen.getByTestId('deck-sheet-edit-open'))
    fireEvent.change(screen.getByTestId('deck-sheet-edit-state'), { target: { value: 'cancelled' } })
    fireEvent.click(screen.getByTestId('deck-sheet-edit-save'))
    expect((await screen.findByTestId('deck-sheet-refused')).textContent).toMatch(/./)
    expect(api.postState).not.toHaveBeenCalled()
    fireEvent.change(screen.getByTestId('deck-sheet-edit-reason'), { target: { value: 'no longer needed' } })
    fireEvent.click(screen.getByTestId('deck-sheet-edit-save'))
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 3, to: 'cancelled', reason: 'no longer needed' }))
    expect(await screen.findByTestId('deck-sheet-edit')).toBeTruthy()
    expect(api.patchItem).not.toHaveBeenCalled()
  })
})

describe('the estimate of a row that has an estimate below it', () => {
  it('is read with "the sum of the rows below" beside it and is not offered in the form, while the row below is written as before', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    await show()
    act(() => openRowSheet('personal', 2))
    expect(fieldOf('estimate').textContent).toContain(en['deck.sheet_estimate_summed'])
    fireEvent.click(screen.getByTestId('deck-sheet-edit-open'))
    expect(screen.getByTestId('deck-sheet-edit-summed')).toBeTruthy()
    for (const key of ['estimate_head_pct', 'estimate_children_pct', 'estimate_hours']) expect(screen.queryByTestId(`deck-sheet-edit-${key}`)).toBeNull()
    expect(screen.getByTestId('deck-sheet-edit-description')).toBeTruthy()
    act(() => openRowSheet('personal', 3))
    if (screen.queryByTestId('deck-sheet-edit-open')) fireEvent.click(screen.getByTestId('deck-sheet-edit-open'))
    expect(screen.getByTestId('deck-sheet-edit-estimate_hours')).toBeTruthy()
    expect(screen.queryByTestId('deck-sheet-edit-summed')).toBeNull()
  })
})

describe('what presses the sheet open', () => {
  it('is the card of the kanban and the title of a task of the gantt (a goal and a project go to their page)', async () => {
    const view = render(<><KanbanView /><DeckSheet /></>)
    const card = (await screen.findAllByTestId('deck-kanban-card')).find((node) => node.textContent.includes('Doors for the tabs'))
    fireEvent.click(within(card).getByTestId('deck-kanban-open'))
    expect(within(sheet()).getByTestId('deck-sheet-title').textContent).toBe('Doors for the tabs')
    act(() => closeSheet())
    view.unmount()
    render(<><GanttView view={readTableView({})} /><DeckSheet /></>)
    const pick = (await screen.findAllByTestId('deck-table-open')).find((node) => node.textContent === 'Doors for the tabs')
    fireEvent.click(pick)
    expect(within(sheet()).getByTestId('deck-sheet-title').textContent).toBe('Doors for the tabs')
  })

  it('is a day of a row on the grid (the sheet of the row) and an event of a calendar (the sheet of the event, read only)', async () => {
    await show()
    act(() => pressEvent({ event: { extendedProps: { row: { book: 'personal', id: 3 } } } }))
    expect(within(sheet()).getByTestId('deck-sheet-title').textContent).toBe('Doors for the tabs')
    const event = {
      id: 'e1', book: 'personal', color: '#112233', title: 'Dentist', start: '2026-12-21T10:00:00+09:00', end: '2026-12-21T11:00:00+09:00', all_day: false,
      location: 'Clinic', description: 'Bring the card\nand the x-rays', calendar_name: 'Family', html_link: 'https://www.google.com/calendar/event?eid=x',
      organizer: { name: 'Cy', email: 'cy@example.com' }, meeting_url: 'https://meet.google.com/aaa',
      attachments: [{ title: 'Slides', url: 'https://drive.google.com/file/d/1/view' }],
      guests: [{ name: 'Aki', email: 'aki@example.com', response: 'accepted' }, { name: null, email: 'bo@example.com', response: 'needsAction' }],
    }
    act(() => pressEvent({ event: { extendedProps: { calendarEvent: event, tag: null } } }))
    expect(within(sheet()).getByTestId('deck-sheet-title').textContent).toBe('Dentist')
    expect(within(sheet()).getByTestId('deck-sheet-fields').querySelector('[data-field="event_when"]').textContent).toMatch(/12\/21 \d\d:\d\d – \d\d:\d\d/)
    expect(screen.queryByTestId('deck-sheet-edit-open')).toBeNull()
    const field = (name) => within(sheet()).getByTestId('deck-sheet-fields').querySelector(`[data-field="${name}"]`)
    expect(field('event_location').textContent).toContain('Clinic')
    expect([...field('event_description').querySelectorAll('p')].map((line) => line.textContent)).toEqual(['Bring the card', 'and the x-rays'])
    expect([...field('event_guests').querySelectorAll('p')].map((line) => line.textContent)).toEqual(['Aki (going)', 'bo@example.com'])
    expect(field('event_calendar_name').textContent).toContain('Family')
    expect(field('event_organizer').textContent).toContain('Cy')
    const opened = (name) => {
      const link = field(name).querySelector('a')
      return [link.textContent, link.getAttribute('href'), link.getAttribute('target'), link.getAttribute('rel')]
    }
    expect(opened('event_link')).toEqual(['Open in the calendar', 'https://www.google.com/calendar/event?eid=x', '_blank', 'noopener noreferrer'])
    expect(opened('event_meeting')).toEqual(['Join the meeting', 'https://meet.google.com/aaa', '_blank', 'noopener noreferrer'])
    expect(opened('event_attachments')).toEqual(['Slides', 'https://drive.google.com/file/d/1/view', '_blank', 'noopener noreferrer'])
    expect(screen.queryByTestId('deck-sheet-event-note')).toBeNull()
  })
})

describe('the zoom of the sheet', () => {
  useDeviceStorage()

  it('has its buttons in the head before the ×, draws what slides larger and smaller, and keeps a zoom of its own for the sheets', async () => {
    keep({ table: 0.5 })
    await show()
    act(() => openRowSheet('personal', 3))
    const head = await screen.findByTestId('deck-sheet').then((node) => node.querySelector('.deck-sheet-head'))
    expect(head.querySelector('[data-testid="deck-zoom"]')).not.toBeNull()
    expect(screen.getByTestId('deck-sheet-body').querySelector('.deck-zoom-body')).not.toBeNull()
    expect(percentOf('sheet')).toBe('100%')
    await expectButtonsZoom('sheet')
    fireEvent.click(screen.getByTestId('deck-zoom-out'))
    await waitFor(() => expect(kept()).toEqual({ table: 0.5, sheet: 0.8 }))
    // the next sheet starts from what the device kept for the sheets
    act(() => openRowSheet('personal', 4))
    await waitFor(() => expect(percentOf('sheet')).toBe('80%'))
  })
})