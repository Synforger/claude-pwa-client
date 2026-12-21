// @vitest-environment jsdom
//
// Where a press on a row's title in the gantt or the kanban goes: the page of a goal, a project or a milestone, the sheet of the row on its project's page for any other row.
import { describe, it, expect, afterEach } from 'vitest'
import { act } from '@testing-library/react'
import { pressKindOf, pressRow } from '../../../src/features/deck/openSheetPress.js'
import { applyBoardRead, resetBoard } from '../../../src/features/deck/boardState.js'
import { closePage, getSnapshot as getPage } from '../../../src/features/deck/pages/pageState.js'
import { closeSheet, getSnapshot } from '../../../src/features/deck/sheetState.js'
import { OUTLOOK_RESPONSE, PERSONAL_ITEMS, TODAY } from './sampleBoard.js'

afterEach(() => act(() => { closeSheet(); closePage(); resetBoard() }))

describe('where a title leads', () => {
  it('is the page of its own kind for a goal, a project and a milestone', () => {
    expect(['goal', 'project', 'milestone'].map((level) => pressKindOf({ level }))).toEqual(['goal', 'project', 'milestone'])
  })

  it('is the row on its project\'s page for a task, a request and a subtask', () => {
    expect(['task', 'request', 'subtask'].map((level) => pressKindOf({ level }))).toEqual(['row', 'row', 'row'])
  })
})

describe('a press on a title', () => {
  it('goes to the page of a goal, a project and a milestone', () => {
    for (const level of ['goal', 'project', 'milestone']) {
      pressRow({ level, book: 'personal', id: 1, title: 'X' })
      expect(getPage().page).toEqual({ kind: level, book: 'personal', id: 1 })
    }
  })

  it('opens a task as the sheet of the row over its project\'s page', () => {
    act(() => applyBoardRead({ items: { today: TODAY, books: [{ name: 'personal', items: PERSONAL_ITEMS, links: [], health_advice: {} }] }, outlook: OUTLOOK_RESPONSE }))
    pressRow({ level: 'task', book: 'personal', id: 5, title: 'T', parent_id: 2 })
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
    expect(getSnapshot().target).toEqual({ kind: 'row', book: 'personal', id: 5 })
  })
})
