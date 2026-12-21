// @vitest-environment jsdom
//
// Where a press on a row's title in the gantt or the kanban goes: the page of a goal, a project or a milestone, the sheet of the row on its project's page for any other row.
import { describe, it, expect, afterEach } from 'vitest'
import { pressKindOf, pressRow } from '../../../src/features/deck/openSheetPress.js'
import { closeSheet, getSnapshot } from '../../../src/features/deck/sheetState.js'

afterEach(() => closeSheet())

describe('where a title leads', () => {
  it('is the page of its own kind for a goal, a project and a milestone', () => {
    expect(['goal', 'project', 'milestone'].map((level) => pressKindOf({ level }))).toEqual(['goal', 'project', 'milestone'])
  })

  it('is the row on its project\'s page for a task, a request and a subtask', () => {
    expect(['task', 'request', 'subtask'].map((level) => pressKindOf({ level }))).toEqual(['row', 'row', 'row'])
  })
})

describe('a press on a title', () => {
  it('opens the row where it is kept until the pages are in: the sheet of a row of this machine', () => {
    pressRow({ level: 'task', book: 'personal', id: 7, title: 'T' })
    expect(getSnapshot().target).toEqual({ kind: 'row', book: 'personal', id: 7 })
  })

  it('opens a goal the same way for now', () => {
    pressRow({ level: 'goal', book: 'personal', id: 1, title: 'G' })
    expect(getSnapshot().target).toEqual({ kind: 'row', book: 'personal', id: 1 })
  })
})
