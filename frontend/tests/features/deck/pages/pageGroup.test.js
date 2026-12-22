import { describe, it, expect } from 'vitest'
import { firstFormOf, pageScreenOf } from '../../../../src/features/deck/pages/pageGroup.js'

describe('the screen word of a page\'s group', () => {
  it('is one of nine: the kind of page and the view it is seen in', () => {
    const words = ['goal', 'project', 'milestone'].flatMap((kind) => ['table', 'kanban', 'gantt'].map((view) => pageScreenOf(kind, view)))
    expect(new Set(words).size).toBe(9)
    expect(pageScreenOf('goal', 'table')).toBe('page-theme-table')
    expect(pageScreenOf('milestone', 'gantt')).toBe('page-milestone-gantt')
  })
})

describe('the first form of a group', () => {
  it('lists the tasks of a theme headed by theme, the PJs of a milestone headed by milestone and the tasks of a PJ with no heading', () => {
    const shape = (kind) => { const { display } = firstFormOf(kind, 'table'); return [display.rowKind, display.tableGroup] }
    expect(shape('goal')).toEqual(['task', ['theme']])
    expect(shape('milestone')).toEqual(['project', ['milestone']])
    expect(shape('project')).toEqual(['task', []])
  })

  it('is in the view of its group, with no filter, and the headings count as chosen so that the gantt keeps them', () => {
    const form = firstFormOf('milestone', 'gantt')
    expect(form.kind).toBe('gantt')
    expect(form.split).toEqual({ machine: 'all', kind: 'all', tier: 'all', agent: 'all' })
    expect(form.display.groupChosen).toBe(true)
  })
})
