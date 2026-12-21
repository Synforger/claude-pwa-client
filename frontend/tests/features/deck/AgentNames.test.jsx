// @vitest-environment jsdom
//
// The screens write an agent by the name its settings give it, never by its id: a row of the other machine is named by that machine's table (an agent id is the id of that machine's own
// settings), the choices of the bar are named the same way, and an id no table holds is said as an unknown agent and kept in the console once.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn(), postReorder: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import TaskSeat from '../../../src/features/deck/TaskSeat.jsx'
import { machineLabel, resetAgentNames, takeAgentNames } from '../../../src/features/deck/agentNames.js'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { choose as chooseSeat, resetSeats } from '../../../src/features/deck/seatState.js'
import { resetSplit } from '../../../src/features/deck/splitState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, row } from './sampleBoard.js'
import { MACHINE, PEERS_ANSWER } from './samplePeers.js'

// The other machine (`home`) keeps its rows under agents of ITS settings: `agent_a` there is another agent than `agent_a` here, and `agent_h` is known only there.
const peerRow = (id, level, parent, title, extra) => ({ ...row(id, level, parent, 1, title, extra), machine: MACHINE, open_url: `http://home.test:8765/?deck=item&book=personal&id=${id}`, talk_url: '' })
const HOME_BOOK = {
  name: 'personal', machine: MACHINE, kind: 'personal', links: [], health_advice: {}, obstacles: {}, working_children: {},
  items: [
    peerRow(501, 'goal', null, 'Home goal'),
    peerRow(502, 'project', 501, 'Home project', { owner: 'agent_h:tiers/Home' }),
    peerRow(503, 'task', 502, 'Home task', { assignee: 'agent_h:tiers/Home', due: '2026-12-14' }),
    peerRow(504, 'task', 502, 'Same id, another agent', { assignee: 'agent_a:tiers/Shed', due: '2026-12-14' }),
    peerRow(505, 'task', 502, 'Nobody knows', { assignee: 'agent_q:tiers/Lost', due: '2026-12-14' }),
  ],
}
const RESPONSE = {
  ...ITEMS_RESPONSE, machines: [{ machine: MACHINE, books: [HOME_BOOK] }], ...PEERS_ANSWER,
  peer_agents: { [MACHINE]: { agent_h: 'Helper', agent_a: 'Shed Keeper' } },
}

beforeEach(() => {
  vi.stubGlobal('localStorage', { getItem: () => null, setItem: () => {}, removeItem: () => {} })
  api.fetchItems.mockResolvedValue(RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  vi.spyOn(console, 'warn').mockImplementation(() => {})
})

afterEach(() => {
  cleanup()
  act(() => { resetAgentNames(); resetBoard(); resetDeck(); resetFolds(); resetSeats(); resetSplit(); setSessions([]) })
  vi.resetAllMocks()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

// The seat is put on the table, which the rows below are read from; the four choices stand in the face of the "Display ▾" button.
async function show() {
  act(() => chooseSeat({ taskView: 'table' }))
  render(<TaskSeat />)
  await screen.findAllByTestId('deck-table-section')
}

const openFace = () => fireEvent.click(screen.getByTestId('deck-task-display'))

const peerBook = () => screen.getAllByTestId('deck-table-section').find((book) => book.dataset.machine === MACHINE)
const tagOf = (title) => {
  const node = within(peerBook()).getAllByTestId('deck-table-row').find((each) => each.querySelector('[data-testid="deck-table-open"]').textContent === title)
  return node.querySelector('[data-testid="deck-table-tier"]').textContent
}

describe('the names of the agents', () => {
  it('name the tier of a row of the other machine by that machine\'s table: the same id there is another agent, and an id only that machine holds is named', async () => {
    await show()
    expect(tagOf('Home task')).toBe('Helper · Home')
    expect(tagOf('Same id, another agent')).toBe('Shed Keeper · Shed')
    expect(document.body.textContent).not.toMatch(/agent_h|agent_q/)
  })

  it('say an agent no table holds as unknown, never as its id, and keep the id once in the console', async () => {
    await show()
    expect(tagOf('Nobody knows')).toBe('(unknown agent) · Lost')
    const kept = console.warn.mock.calls.filter(([text]) => String(text).includes('agent_q'))
    expect(kept).toHaveLength(1)
  })

  it('name the choices of the face: the agents and the tiers of each, by name', async () => {
    await show()
    openFace()
    const labels = (testId) => [...screen.getByTestId(testId).querySelectorAll('option')].map((node) => node.textContent)
    expect(labels('deck-task-split-agent')).toEqual(expect.arrayContaining(['All', 'Alpha', 'Helper']))
    expect(labels('deck-task-split-agent').join(' ')).not.toMatch(/agent_/)
    expect(labels('deck-task-split-tier').join(' | ')).toMatch(/Helper · Home and below/)
    expect(labels('deck-task-split-tier').join(' | ')).not.toMatch(/agent_/)
  })
})

describe('the names of the machines', () => {
  it('write a machine by the name its settings give it, the other machine by what it gave for itself, and by its name when none was given', () => {
    takeAgentNames({ machine: 'company', machine_display_name: 'Company Mac', peer_machine_names: { home: 'Home Mac' }, agents: {}, peer_agents: {} })
    expect(machineLabel(null)).toBe('Company Mac')
    expect(machineLabel('company')).toBe('Company Mac')
    expect(machineLabel('home')).toBe('Home Mac')
    expect(machineLabel('shed')).toBe('shed')
    // an answer of a version before this one leaves what is known
    takeAgentNames({ machine: 'company', agents: {} })
    expect(machineLabel('company')).toBe('Company Mac')
  })

  it('head each machine\'s rows with that name, and the tag of a row of the other machine too', async () => {
    api.fetchItems.mockResolvedValue({ ...RESPONSE, machine: 'work', machine_display_name: 'Work Mac', peer_machine_names: { [MACHINE]: 'Shed Mac' } })
    await show()
    expect(peerBook().querySelector('[data-testid="deck-table-machine"]').textContent).toBe('Shed Mac')
  })
})
