import { describe, it, expect } from 'vitest'
import { ganttLines } from '../../../src/features/deck/ganttLines.js'
import { rangeOf } from '../../../src/features/deck/ganttRange.js'
import { buildTable } from '../../../src/features/deck/table/tableRows.js'
import { TODAY, row } from './sampleBoard.js'

const range = rangeOf(TODAY, 'quarter')
const FLAGS = { closedMode: 'hide', showCancelled: false, showProvisional: false, showRequests: true }
const BY_HAND = [{ column: 'hand', direction: 'asc' }]
const ITEMS = [
  row(1, 'goal', null, 1, 'Ship'),
  row(2, 'project', 1, 1, 'Core'),
  row(3, 'task', 2, 1, 'Write', { start_planned: '2026-12-08', due: '2026-12-14', deadline: '2026-12-16', labels: ['a'] }),
  row(4, 'subtask', 3, 1, 'Sketch', { start_planned: '2026-12-09', due: '2026-12-10' }),
  row(5, 'task', 2, 2, 'Check', { start_planned: '2026-12-15', due: '2026-12-20', labels: ['a', 'b'] }),
  row(6, 'task', 2, 3, 'Idle'),
  row(7, 'project', 1, 2, 'Empty'),
  row(8, 'goal', null, 2, 'Standing', { permanent_key: 'standing' }),
  row(9, 'task', 8, 1, 'Late one', { start_planned: '2026-12-01', due: '2026-12-05', marks: ['overdue'] }),
]
const BOOK = { name: 'personal', items: ITEMS, links: [] }

const linesOf = ({ rowKind = 'task', groups = [], shut = [], flags = FLAGS, sort = BY_HAND, named = false, labelSplit = false, sections } = {}) => {
  const table = buildTable({ books: [BOOK], rootId: null, rowKind, groups, sort, columns: null, scope: null, flags, labelSplit, today: TODAY })
  return ganttLines(sections ?? [{ machine: null, table }], { range, shut: new Set(shut), showCancelled: false, named })
}
const titles = (lines) => lines.map((line) => (line.type === 'row' ? `${line.request ? '  ' : ''}${line.item.title}` : line.type === 'heading' ? `# ${line.node.value?.title ?? line.node.value ?? 'none'}` : line.type))

describe('the lines of the gantt', () => {
  it('are the rows of the table in its order, a request under its task and one row high each', () => {
    expect(titles(linesOf())).toEqual(['Write', '  Sketch', 'Check', 'Idle', 'Late one'])
    expect(linesOf().every((line) => line.type === 'row' && line.section === 0)).toBe(true)
  })

  it('follow the order the face stacks, as the table does', () => {
    const byName = linesOf({ sort: [{ column: 'name', direction: 'desc' }] })
    expect(titles(byName)).toEqual(['Write', '  Sketch', 'Late one', 'Idle', 'Check'])
  })

  it('leave out the requests when the face makes them no rows', () => {
    expect(titles(linesOf({ flags: { ...FLAGS, showRequests: false } }))).toEqual(['Write', 'Check', 'Idle', 'Late one'])
  })

  it('list the rows of the kind the face chose: a theme and a PJ sum up the tasks under them', () => {
    const themes = linesOf({ rowKind: 'theme' })
    expect(titles(themes)).toEqual(['Ship', 'Standing'])
    expect(themes[0]).toMatchObject({ isSummary: true, level: 'goal' })
    expect(themes[0].span).toMatchObject({ start: '2026-12-08', end: '2026-12-20' })
    // a standing row holds no day of its own: no bar
    expect(themes[1].bar).toBeNull()
    const projects = linesOf({ rowKind: 'project' })
    expect(titles(projects)).toEqual(['Core', 'Empty'])
    expect(projects[0].span).toMatchObject({ start: '2026-12-08', end: '2026-12-20' })
    expect(projects[1].span).toBeNull()
  })

  it('have a heading line for each heading the face stacks, with a bar that sums up the rows under it, and the rows under it when it is open', () => {
    const lines = linesOf({ groups: ['project'] })
    expect(titles(lines)).toEqual(['# Core', 'Write', '  Sketch', 'Check', 'Idle', '# none', 'Late one'])
    const [core] = lines
    expect(core).toMatchObject({ type: 'heading', depth: 0, open: true })
    expect(core.span).toMatchObject({ start: '2026-12-08', end: '2026-12-20' })
    expect(core.bar).toMatchObject({ from: 3, to: 15 })
  })

  it('cut the tasks of a PJ under a heading for each label when the face asks for it, as the table does', () => {
    expect(titles(linesOf({ groups: ['project'], labelSplit: true }))).toEqual(['# Core', '# a', 'Write', '  Sketch', 'Check', '# b', 'folded', '# none', 'Idle', '# none', 'Late one'])
  })

  it('leave out the lines under a heading that is folded and keep the heading\'s bar', () => {
    const open = linesOf({ groups: ['project'] })
    const shutId = open[0].key
    const folded = linesOf({ groups: ['project'], shut: [`0/${shutId}`] })
    expect(titles(folded)).toEqual(['# Core', '# none', 'Late one'])
    expect(folded[0]).toMatchObject({ open: false })
    expect(folded[0].span).toEqual(open[0].span)
    // an id that is not a heading's changes nothing
    expect(titles(linesOf({ groups: ['project'], shut: ['0/nothing'] }))).toEqual(titles(open))
  })

  it('put a heading inside a heading one step in', () => {
    const lines = linesOf({ groups: ['project', 'label'] })
    expect(lines.filter((line) => line.type === 'heading').map((line) => line.depth)).toEqual([0, 1, 1, 1, 0, 1])
  })

  it('put a row that stands in two places under the first as a row and under the other as a folded line with no bar', () => {
    const lines = linesOf({ groups: ['label'] })
    const folded = lines.filter((line) => line.type === 'folded')
    expect(folded).toHaveLength(1)
    expect(folded[0]).toMatchObject({ span: null, bar: null })
    expect(folded[0].node.row.item.title).toBe('Check')
  })

  it('have a bar from the start to the due day, the deadline\'s place, and a late row\'s mark', () => {
    const [write, , , , late] = linesOf()
    expect(write).toMatchObject({ level: 'task', isSummary: false, isLate: false, bar: { from: 3, to: 9, deadlineAt: 11 } })
    expect(late.isLate).toBe(true)
  })

  it('say a row with no day has none, and the table\'s key finds it', () => {
    const idle = linesOf().find((line) => line.item?.title === 'Idle')
    expect(idle).toMatchObject({ noDate: true, bar: null, key: 'personal:6' })
  })

  it('stand one table after the other, each with the name of its machine over it when the names stand', () => {
    const table = buildTable({ books: [BOOK], rootId: null, rowKind: 'task', groups: [], sort: BY_HAND, columns: null, scope: null, flags: FLAGS, labelSplit: true, today: TODAY })
    const lines = linesOf({ sections: [{ machine: null, table }, { machine: 'other', table }], named: true })
    expect(lines.filter((line) => line.type === 'machine').map((line) => [line.machine, line.section])).toEqual([[null, 0], ['other', 1]])
    expect(lines.filter((line) => line.type === 'row').map((line) => line.section)).toEqual([0, 0, 0, 0, 0, 1, 1, 1, 1, 1])
  })
})
