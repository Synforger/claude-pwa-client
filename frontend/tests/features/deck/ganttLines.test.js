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
  row(30, 'milestone', null, 9, 'Release', { due: '2026-12-24' }),
]
const LINKS = [{ id: 1, kind: 'milestone', item_id: 2, other_id: 30, external_db: null }]
const BOOK = { name: 'personal', items: ITEMS, links: LINKS }

const OPEN = { goal: true, project: true, task: false }
const tableOf = (rowKind, extra = {}) => buildTable({ books: [BOOK], rootId: null, rowKind, groups: [], sort: BY_HAND, columns: null, scope: null, flags: FLAGS, labelSplit: false, today: TODAY, ...extra })

const linesOf = ({ rowKind = 'task', groups = [], pressed = [], openLevels = OPEN, flags = FLAGS, sort = BY_HAND, named = false, labelSplit = false, milestones = false, sections } = {}) => {
  const table = tableOf(rowKind, { groups, flags, sort, labelSplit })
  const withMilestones = milestones ? { milestoneTable: tableOf('milestone') } : {}
  return ganttLines(sections ?? [{ machine: null, table, ...withMilestones }], { range, pressed: new Map(pressed), openLevels, showCancelled: false, showRequests: flags.showRequests, named })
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

  it('hold the requests of a task in one folded line that counts them when the face makes them no rows, and open it when it is pressed or the tasks are open at first', () => {
    const noRows = { ...FLAGS, showRequests: false }
    const lines = linesOf({ flags: noRows })
    expect(titles(lines)).toEqual(['Write', 'requests', 'Check', 'Idle', 'Late one'])
    expect(lines[1]).toMatchObject({ type: 'requests', count: 1, asked: 0, open: false, foldKey: '0/req:personal:3', guides: ['task'] })
    expect(titles(linesOf({ flags: noRows, pressed: [['0/req:personal:3', true]] }))).toEqual(['Write', 'requests', '  Sketch', 'Check', 'Idle', 'Late one'])
    expect(titles(linesOf({ flags: noRows, openLevels: { ...OPEN, task: true } }))).toEqual(['Write', 'requests', '  Sketch', 'Check', 'Idle', 'Late one'])
    // a press goes before what is open at first
    expect(titles(linesOf({ flags: noRows, openLevels: { ...OPEN, task: true }, pressed: [['0/req:personal:3', false]] }))).toEqual(['Write', 'requests', 'Check', 'Idle', 'Late one'])
  })

  it('count the requests that wait for the operator on the folded line', () => {
    const items = ITEMS.map((item) => (item.id === 4 ? { ...item, assignee: 'operator' } : item))
    const table = buildTable({ books: [{ ...BOOK, items }], rootId: null, rowKind: 'task', groups: [], sort: BY_HAND, columns: null, scope: null, flags: { ...FLAGS, showRequests: false }, labelSplit: false, today: TODAY })
    const lines = ganttLines([{ machine: null, table }], { range, pressed: new Map(), openLevels: OPEN, showCancelled: false, showRequests: false, named: false })
    expect(lines.find((line) => line.type === 'requests')).toMatchObject({ count: 1, asked: 1 })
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
    expect(titles(lines)).toEqual(['# Core', 'Write', '  Sketch', 'Check', 'Idle', 'Late one'])
    const [core] = lines
    expect(core).toMatchObject({ type: 'heading', depth: 0, open: true, level: 'project', guide: 'project' })
    expect(core.span).toMatchObject({ start: '2026-12-08', end: '2026-12-20' })
    expect(core.bar).toMatchObject({ from: 3, to: 15 })
  })

  it('cut the tasks of a PJ under a heading for each label when the face asks for it, as the table does', () => {
    expect(titles(linesOf({ groups: ['project'], labelSplit: true }))).toEqual(['# Core', '# a', 'Write', '  Sketch', 'Check', '# b', 'Check', '# none', 'Idle', 'Late one'])
  })

  it('leave out the lines under a heading that is folded and keep the heading\'s bar', () => {
    const open = linesOf({ groups: ['project'] })
    const folded = linesOf({ groups: ['project'], pressed: [[`0/${open[0].key}`, false]] })
    expect(titles(folded)).toEqual(['# Core', 'Late one'])
    expect(folded[0]).toMatchObject({ open: false })
    expect(folded[0].span).toEqual(open[0].span)
    // an id that is not a heading's changes nothing
    expect(titles(linesOf({ groups: ['project'], pressed: [['0/nothing', false]] }))).toEqual(titles(open))
  })

  it('open a heading by what is open at first for its kind, and a press goes before it', () => {
    const shut = { goal: false, project: false, task: false }
    const closed = linesOf({ groups: ['theme', 'project'], openLevels: shut })
    expect(titles(closed)).toEqual(['# Ship', '# Standing'])
    expect(closed.every((line) => line.open === false)).toBe(true)
    const pressedOpen = linesOf({ groups: ['theme', 'project'], openLevels: shut, pressed: [[`0/${closed[0].key}`, true]] })
    expect(titles(pressedOpen)).toEqual(['# Ship', '# Core', '# Standing'])
    // a kind of heading that has no choice (a holder, a state, a label) is open
    expect(linesOf({ groups: ['label'], openLevels: shut }).find((line) => line.type === 'heading').open).toBe(true)
  })

  it('put a heading inside a heading one step in, and give each line the levels of the headings above it for the lines at its left', () => {
    const lines = linesOf({ groups: ['project', 'label'] })
    expect(lines.filter((line) => line.type === 'heading').map((line) => line.depth)).toEqual([0, 1, 1, 1, 0])
    const tree = linesOf({ groups: ['theme', 'project'] })
    expect(tree.map((line) => [line.type === 'row' ? line.item.title : `# ${line.node.value?.title ?? 'none'}`, line.guides.join('>')])).toEqual([
      ['# Ship', ''], ['# Core', 'goal'], ['Write', 'goal>project'], ['Sketch', 'goal>project>task'], ['Check', 'goal>project'], ['Idle', 'goal>project'],
      ['# Standing', ''], ['Late one', 'goal'],
    ])
  })

  it('put each heading of the first step, the milestones and each machine in a box of its own', () => {
    const boxes = (lines) => lines.map((line) => line.box)
    expect(boxes(linesOf({ groups: ['theme', 'project'] }))).toEqual([0, 0, 0, 0, 0, 0, 1, 1])
    expect(new Set(boxes(linesOf())).size).toBe(1)
    const withMilestones = linesOf({ groups: ['theme', 'project'], milestones: true })
    expect(withMilestones.filter((line) => line.level === 'milestone').map((line) => line.box)).toEqual([0])
    expect(withMilestones.find((line) => line.type === 'heading').box).toBe(1)
  })

  it('put a row that stands in two places whole in both, with its bar, the number of its places and a line name of its own', () => {
    const lines = linesOf({ groups: ['label'] })
    const checks = lines.filter((line) => line.type === 'row' && line.item.title === 'Check')
    expect(checks).toHaveLength(2)
    expect(checks.map((line) => line.places)).toEqual([2, 2])
    expect(checks[0].bar).not.toBeNull()
    expect(checks[1].bar).toEqual(checks[0].bar)
    expect(checks.map((line) => line.key)).toEqual([checks[0].key, checks[0].key])
    expect(new Set(lines.map((line) => `${line.type}:${line.id}`)).size).toBe(lines.length)
    expect(lines.some((line) => line.type === 'folded')).toBe(false)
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

  it('start with the milestones as rows, each with the PJs tied to it, and leave the milestones a PJ works toward to the headings and the bars', () => {
    const make = (rowKind, groups = []) => buildTable({ books: [BOOK], rootId: null, rowKind, groups, sort: BY_HAND, columns: null, scope: null, flags: FLAGS, labelSplit: false, today: TODAY })
    const lines = ganttLines([{ machine: null, table: make('task', ['project']), milestoneTable: make('milestone') }], { range, pressed: new Map(), openLevels: OPEN, showCancelled: false, showRequests: true, named: false })
    expect(titles(lines).slice(0, 3)).toEqual(['Release', '# Core', 'Write'])
    expect(lines[0]).toMatchObject({ level: 'milestone', bar: { from: 19, to: 19 } })
    expect(lines[0].projects.map((project) => project.title)).toEqual(['Core'])
    expect(lines[1].milestones).toBeUndefined()
    const asRows = ganttLines([{ machine: null, table: make('project') }], { range, pressed: new Map(), openLevels: OPEN, showCancelled: false, showRequests: true, named: false })
    expect(asRows[0].milestones).toBeUndefined()
  })

  it('stand one table after the other, each with the name of its machine over it when the names stand', () => {
    const table = buildTable({ books: [BOOK], rootId: null, rowKind: 'task', groups: [], sort: BY_HAND, columns: null, scope: null, flags: FLAGS, labelSplit: true, today: TODAY })
    const lines = linesOf({ sections: [{ machine: null, table }, { machine: 'other', table }], named: true })
    expect(lines.filter((line) => line.type === 'machine').map((line) => [line.machine, line.section])).toEqual([[null, 0], ['other', 1]])
    expect(lines.filter((line) => line.type === 'row').map((line) => line.section)).toEqual([0, 0, 0, 0, 0, 1, 1, 1, 1, 1])
    expect(lines.filter((line) => line.type === 'machine').map((line) => line.box)).toEqual([0, 2])
  })
})
