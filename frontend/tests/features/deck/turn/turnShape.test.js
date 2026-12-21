// The choices of "your turn" as a table (turn/turnShape.js): what each is held to, the columns that are drawn, and the view a preset of the screen keeps.
import { describe, it, expect } from 'vitest'
import { DEFAULT_TURN_VIEW, appliedOfTurnPreset, readTurnSort, readTurnView, shownTurnColumns, turnPresetOf } from '../../../../src/features/deck/turn/turnShape.js'
import { NO_SPLIT } from '../../../../src/features/deck/splitScope.js'

describe('what is read from the device', () => {
  it('starts from the bands of the due day, the nearest day first and the first columns when nothing is kept', () => {
    expect(readTurnView(undefined)).toEqual(DEFAULT_TURN_VIEW)
    expect(readTurnView({ tableGroup: ['state'] })).toEqual(DEFAULT_TURN_VIEW)
  })

  it('holds the headings, the order and the columns to what the table offers: one it does not know or one twice is dropped', () => {
    expect(readTurnView({ turnGroup: ['state', 'nope', 'state', 'theme'], turnSort: [{ column: 'rank', direction: 'desc' }, { column: 'hand', direction: 'asc' }, { column: 'rank', direction: 'asc' }, { column: 'moved' }], turnColumns: ['tab', 'x', 'project'] })).toEqual({
      turnGroup: ['state', 'theme'],
      turnSort: [{ column: 'rank', direction: 'desc' }, { column: 'moved', direction: 'asc' }],
      turnColumns: ['project', 'tab'],
    })
  })

  it('keeps an empty stack of headings and of the order (a choice made), and takes a value that is not a list as the first one', () => {
    expect(readTurnView({ turnGroup: [], turnSort: [] }).turnGroup).toEqual([])
    expect(readTurnSort([])).toEqual([])
    expect(readTurnSort('due')).toEqual(DEFAULT_TURN_VIEW.turnSort)
  })
})

describe('the columns drawn', () => {
  it('are the first ones, with the way to the conversation last', () => {
    expect(shownTurnColumns({ columns: null, groups: [] })).toEqual(['project', 'task', 'state', 'due', 'deadline', 'tab', 'assignee', 'go'])
  })

  it('leave out the ones a heading says, and keep the order of the columns whatever the order they were chosen in', () => {
    expect(shownTurnColumns({ columns: ['assignee', 'theme', 'state', 'project'], groups: ['state', 'project'] })).toEqual(['theme', 'assignee', 'go'])
    expect(shownTurnColumns({ columns: [], groups: [] })).toEqual(['go'])
  })
})

describe('the view of a preset', () => {
  const display = { turnGroup: ['milestone', 'state'], turnSort: [{ column: 'waiting', direction: 'desc' }], turnColumns: ['theme', 'tab'] }

  it('keeps the filters of the split, the headings, the order and the columns, and puts them back as they were', () => {
    const view = turnPresetOf({ split: { ...NO_SPLIT, kind: 'personal', tier: 'below:agent_a:tiers/AP' }, display })
    expect(view).toEqual({ kind: 'turn', filters: { book: ['personal'], tier: ['below:agent_a:tiers/AP'] }, group: ['milestone', 'state'], sort: [{ column: 'waiting', direction: 'desc' }], columns: ['theme', 'tab'] })
    expect(appliedOfTurnPreset(view)).toEqual({ split: { ...NO_SPLIT, kind: 'personal', tier: 'below:agent_a:tiers/AP' }, display })
  })

  it('keeps null columns as "the first columns", and is not a view of this table when the kind is another', () => {
    expect(turnPresetOf({ split: NO_SPLIT, display: { ...display, turnColumns: null } }).columns).toBeNull()
    expect(appliedOfTurnPreset({ kind: 'table', group: [] })).toBeNull()
    expect(appliedOfTurnPreset(null)).toBeNull()
  })
})
