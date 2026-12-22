import { describe, it, expect } from 'vitest'
import { buildTable } from '../../../../src/features/deck/table/tableRows.js'
import { parseTierId } from '../../../../src/features/deck/tierId.js'
import { TIER_DECK, row as itemRow } from '../sampleBoard.js'
import { BETA, DECK_TABLE, ENRICH, KINDS_BOOK, KINDS_ITEMS, LONELY, PLATFORM, RELEASE, TODAY, UPKEEP, WRITE_TABLE } from './kindsBoard.js'

const FLAGS = { closedMode: 'hide', showCancelled: false, showProvisional: false, showRequests: true }
const BY_NAME = [{ column: 'name', direction: 'asc' }]
const build = (extra = {}) => buildTable({ books: [KINDS_BOOK], rootId: null, rowKind: 'task', groups: [], sort: BY_NAME, columns: null, scope: null, flags: FLAGS, labelSplit: true, today: TODAY, ...extra })

/** The tree as one line of words for each node, indented by depth: `# title (count)` for a heading, the title for a line, `[N]` after the title of a line whose row stands in N places. */
function outline(nodes, depth = 0) {
  return nodes.flatMap((node) => {
    const pad = '  '.repeat(depth)
    if (node.type === 'line') return [`${pad}${node.row.item.title}${node.places > 1 ? ` [${node.places}]` : ''}`, ...node.requests.map((request) => `${pad}  - ${request.item.title}`)]
    const word = node.value?.title ?? node.value ?? 'none'
    return [`${pad}# ${word} (${node.count})`, ...outline(node.nodes, depth + 1)]
  })
}

describe('the rows a table lists', () => {
  it('are the tasks of a book at first, the done ones left out, and the requests stand under their task', () => {
    const table = build()
    expect(table.rowKind).toBe('task')
    expect(outline(table.nodes)).toEqual(['Doors for the presets', 'Keep the servers', 'Plain task', 'Write the table', '  - Write the migration'])
    expect(table.count).toBe(4)
    expect(table.hiddenCount).toEqual({ done: 1, cancelled: 0 })
  })

  it('are the themes, the milestones or the PJs of a book when the face says so', () => {
    expect(outline(build({ rowKind: 'theme' }).nodes)).toEqual(['Enrich life', 'Platform', 'Upkeep'])
    expect(outline(build({ rowKind: 'milestone' }).nodes)).toEqual(['Beta', 'Release 1.0'])
    expect(outline(build({ rowKind: 'project' }).nodes)).toEqual(['Client app', 'Deck table', 'Lonely'])
  })

  it('are the rows under the row a page stands in, whatever their kind of parent', () => {
    expect(outline(build({ rootId: UPKEEP }).nodes)).toEqual(['Doors for the presets', 'Keep the servers', 'Plain task', 'Write the table', '  - Write the migration'])
    expect(outline(build({ rootId: ENRICH, rowKind: 'project' }).nodes)).toEqual(['Client app', 'Deck table'])
    expect(outline(build({ rootId: RELEASE, rowKind: 'project' }).nodes)).toEqual(['Deck table'])
    expect(outline(build({ rootId: LONELY }).nodes)).toEqual([])
  })

  it('show the done rows when the face says so, and count what it leaves out', () => {
    expect(outline(build({ flags: { ...FLAGS, closedMode: 'flow' } }).nodes)).toContain('Sign the app')
  })
})

describe('the columns of a table', () => {
  it('are the four kinds without the one a row is, and the facts, at first', () => {
    expect(build().columns).toEqual(['theme', 'milestone', 'project', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks'])
    expect(build({ rowKind: 'theme' }).columns).toEqual(['milestone', 'project', 'task', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks'])
    expect(build({ rowKind: 'project' }).columns).toEqual(['theme', 'milestone', 'task', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks'])
  })

  it('leave out the kind and the holder or state the headings use, and keep what the face chose', () => {
    expect(build({ groups: ['milestone', 'state'] }).columns).toEqual(['theme', 'project', 'assignee', 'due', 'deadline', 'progress', 'marks'])
    expect(build({ columns: ['project', 'estimate', 'task'] }).columns).toEqual(['project', 'estimate'])
  })
})

describe('each row', () => {
  const only = (rowKind, id, extra = {}) => build({ rowKind, ...extra }).nodes.map((node) => node.row).find((row) => row.item.id === id)

  it('knows the rows it stands in, and a theme has no state', () => {
    const task = only('task', WRITE_TABLE)
    expect(task.places.theme.map((item) => item.title)).toEqual(['Platform', 'Upkeep'])
    expect(task.places.milestone.map((item) => item.title)).toEqual(['Beta'])
    expect(only('theme', UPKEEP).state).toBeNull()
  })

  it('counts the rows of a kind under it, with the done ones, for the kinds the table shows below the row', () => {
    const project = only('project', DECK_TABLE)
    expect(project.below.task.map((item) => item.title)).toEqual(['Write the table', 'Doors for the presets', 'Plain task'])
    expect(only('theme', PLATFORM).below.project.map((item) => item.title)).toEqual(['Deck table', 'Client app'])
    expect(only('project', DECK_TABLE, { columns: ['theme'] }).below).toEqual({})
  })

  it('says how many PJs a milestone has done, a cancelled one apart', () => {
    expect(only('milestone', BETA).progress).toMatchObject({ done: 0, total: 1 })
  })

  it('has the progress Deck derived for a PJ and the count of its requests for a task', () => {
    expect(only('project', DECK_TABLE).progress.total).toBe(3)
    expect(only('task', WRITE_TABLE).progress).toMatchObject({ done: 0, total: 1, doing: 1 })
  })
})

describe('the headings of a table', () => {
  it('nest a theme under the theme it is in, put a row that stands in two parents whole under both, and leave a row in no theme as a line after the headings', () => {
    expect(outline(build({ rowKind: 'project', groups: ['theme'] }).nodes)).toEqual([
      '# Enrich life (2)',
      '  # Platform (2)',
      '    Client app',
      '    Deck table [2]',
      '# Upkeep (1)',
      '  Deck table [2]',
      'Lonely',
    ])
  })

  it('nest a milestone in its upper milestone and stand the rows tied to none after the headings, under no heading', () => {
    const lines = outline(build({ rowKind: 'project', groups: ['milestone'] }).nodes)
    expect(lines).toEqual(['# Release 1.0 (1)', '  # Beta (1)', '    Deck table', 'Client app', 'Lonely'])
  })

  it('stack: the second kind of heading goes inside each heading of the first', () => {
    const lines = outline(build({ groups: ['milestone', 'state'] }).nodes)
    expect(lines).toEqual([
      '# Release 1.0 (3)', '  # Beta (3)', '    # doing (1)', '      Doors for the presets', '    # todo (2)', '      Plain task', '      Write the table', '        - Write the migration',
      '# todo (1)', '  Keep the servers',
    ])
  })

  it('head by the holder, the tiers first and the operator after them, and by the band of the due day', () => {
    const byHolder = build({ groups: ['assignee'] }).nodes
    expect(byHolder.map((node) => node.sample.holder)).toEqual(['agent_a:tiers/AP/tiers/Deck', ' operator'])
    expect(outline(build({ groups: ['due'] }).nodes)).toEqual(['# late (1)', '  Doors for the presets', '# week (1)', '  Write the table', '    - Write the migration', '# later (1)', '  Keep the servers', '# none (1)', '  Plain task'])
  })

  it('cut the tasks of a PJ by label, the ones with none last, and put the task with two labels whole under both, the PJ counting it once', () => {
    expect(outline(build({ groups: ['project'] }).nodes)).toEqual([
      '# Deck table (3)',
      '  # backend (1)',
      '    Doors for the presets [2]',
      '  # frontend (2)',
      '    Doors for the presets [2]',
      '    Write the table',
      '      - Write the migration',
      '  # none (1)',
      '    Plain task',
      'Keep the servers',
    ])
  })

  it('do not cut by label when the face takes the cut off, and cut once when a label heading is already asked for', () => {
    expect(outline(build({ groups: ['project'], labelSplit: false }).nodes)).toEqual(['# Deck table (3)', '  Doors for the presets', '  Plain task', '  Write the table', '    - Write the migration', 'Keep the servers'])
    expect(outline(build({ groups: ['project', 'label'] }).nodes).filter((line) => line.includes('# backend'))).toHaveLength(1)
    expect(outline(build({ groups: ['label', 'project'] }).nodes).filter((line) => line.includes('# backend'))).toHaveLength(1)
    expect(outline(build({ groups: ['project', 'state', 'label'] }).nodes).filter((line) => line.includes('# backend'))).toHaveLength(1)
  })

  it('give every line of a row in two places the number of its places and an id of its own, the row being one', () => {
    const lines = (node) => (node.type === 'heading' ? node.nodes.flatMap(lines) : [node])
    const decks = build({ rowKind: 'project', groups: ['theme'] }).nodes.flatMap(lines).filter((line) => line.row.item.id === DECK_TABLE)
    expect(decks).toHaveLength(2)
    expect(decks.map((line) => line.places)).toEqual([2, 2])
    expect(new Set(decks.map((line) => line.id)).size).toBe(2)
    expect(decks[0].row).toBe(decks[1].row)
  })

  it('count a row once in a heading that holds it in two places, and once in the count of the table', () => {
    // the PJ stands in the theme Platform and in the theme Upkeep; Enrich life holds Platform, so it holds the PJ once, with Client app
    const table = build({ rowKind: 'project', groups: ['theme'] })
    expect(table.count).toBe(3)
    expect(table.nodes.find((node) => node.value?.id === ENRICH).count).toBe(2)
  })

  it('leave out a heading that does not fit the kind of row (a task is never one, a PJ is not headed by a PJ)', () => {
    expect(outline(build({ rowKind: 'project', groups: ['project', 'task'] }).nodes)).toEqual(['Client app', 'Deck table', 'Lonely'])
  })
})

describe('a theme that holds only proposals', () => {
  // the theme holds one PJ that is still a proposal, and a confirmed task under that PJ (which the proposal holds)
  const kinds = { theme_ids: [], milestone_ids: [] }
  const items = [...KINDS_ITEMS, itemRow(61, 'goal', null, 9, 'Only proposals', kinds), itemRow(62, 'project', 61, 1, 'Proposed PJ', { ...kinds, state: 'provisional', theme_ids: [61] }), itemRow(63, 'task', 62, 1, 'Under the proposal', kinds)]
  const countsOf = (extra = {}) => Object.fromEntries(build({ books: [{ ...KINDS_BOOK, items }], rowKind: 'theme', ...extra }).nodes.map((node) => [node.row.item.title, node.row.proposalCount]))

  it('counts the provisional rows under it when it shows nothing else, and none for a theme that shows a confirmed row', () => {
    expect(countsOf()).toMatchObject({ 'Only proposals': 1, 'Enrich life': 0, Platform: 0, Upkeep: 0 })
  })

  it('counts none when the table shows the provisional rows, or when a done row it leaves out is all that is under it', () => {
    expect(countsOf({ flags: { ...FLAGS, showProvisional: true } })['Only proposals']).toBe(0)
    const done = items.map((item) => (item.id === 62 ? { ...item, state: 'done' } : item))
    expect(Object.fromEntries(build({ books: [{ ...KINDS_BOOK, items: done }], rowKind: 'theme' }).nodes.map((node) => [node.row.item.title, node.row.proposalCount]))['Only proposals']).toBe(0)
  })

  it('has none for a row that is not a theme', () => {
    expect(build({ books: [{ ...KINDS_BOOK, items }], rowKind: 'project' }).nodes.every((node) => node.row.proposalCount === 0)).toBe(true)
  })
})

describe('the order of a table', () => {
  it('stacks any number of columns, the hand\'s order among them, and a row with no value comes last', () => {
    const titlesOf = (sort) => outline(build({ rowKind: 'task', sort, flags: { ...FLAGS, closedMode: 'flow' } }).nodes).filter((line) => !line.startsWith(' '))
    expect(titlesOf([{ column: 'assignee', direction: 'asc' }, { column: 'due', direction: 'desc' }, { column: 'name', direction: 'asc' }])).toEqual(['Plain task', 'Sign the app', 'Keep the servers', 'Write the table', 'Doors for the presets'])
    expect(titlesOf([{ column: 'hand', direction: 'asc' }])).toEqual(['Write the table', 'Doors for the presets', 'Plain task', 'Sign the app', 'Keep the servers'])
    expect(titlesOf([{ column: 'project', direction: 'desc' }, { column: 'name', direction: 'asc' }])).toEqual(['Doors for the presets', 'Plain task', 'Write the table', 'Sign the app', 'Keep the servers'])
  })

  it('leaves out a column the table does not draw, so the rows stand in the hand\'s order, the places of the rows above first', () => {
    const titles = (columns) => outline(build({ sort: [{ column: 'due', direction: 'asc' }], columns, flags: { ...FLAGS, closedMode: 'flow' } }).nodes).filter((line) => !line.startsWith(' '))
    expect(titles(['theme'])).toEqual(['Write the table', 'Doors for the presets', 'Plain task', 'Sign the app', 'Keep the servers'])
    expect(titles(['due'])[0]).toBe('Doors for the presets')
  })
})

describe('what the split lets through', () => {
  it('keeps the rows a tier holds and every row above them: a PJ with a task of the tier stays, a PJ of nobody that holds none goes', () => {
    const scope = { ...parseTierId(TIER_DECK), only: false }
    expect(outline(build({ rowKind: 'project', scope }).nodes)).toEqual(['Deck table'])
    expect(outline(build({ rowKind: 'theme', scope }).nodes)).toEqual(['Enrich life', 'Platform', 'Upkeep'])
  })
})

describe('the headings on a page', () => {
  const OTHER = 23
  /** The book with a second milestone beside Beta that the PJ "Deck table" works toward too, and a second milestone Release 1.0 stands beside. */
  const withSideParent = (milestoneIds) => {
    const items = [...KINDS_ITEMS.map((item) => (item.id === DECK_TABLE ? { ...item, milestone_ids: milestoneIds } : item)), itemRow(OTHER, 'milestone', null, 5, 'Other', { due: '2026-12-29', theme_ids: [], milestone_ids: [] })]
    return { ...KINDS_BOOK, items }
  }

  it('leave the row of the page and the rows above it out of the headings: a row tied only to them stands without a heading', () => {
    expect(outline(build({ rootId: PLATFORM, rowKind: 'project', groups: ['theme'] }).nodes)).toEqual(['Client app', 'Deck table'])
    expect(outline(build({ rootId: RELEASE, rowKind: 'project', groups: ['milestone'] }).nodes)).toEqual(['# Beta (1)', '  Deck table'])
    expect(outline(build({ rootId: BETA, rowKind: 'project', groups: ['milestone'] }).nodes)).toEqual(['Deck table'])
  })

  it('make no heading of a parent outside the page, above it or beside it, and give the row no folded line there either', () => {
    const book = withSideParent([BETA, OTHER])
    expect(outline(build({ books: [book], rootId: RELEASE, rowKind: 'project', groups: ['milestone'] }).nodes)).toEqual(['# Beta (1)', '  Deck table'])
    const first = withSideParent([OTHER, BETA])
    expect(outline(build({ books: [first], rootId: RELEASE, rowKind: 'project', groups: ['milestone'] }).nodes)).toEqual(['# Beta (1)', '  Deck table'])
    // the theme page of Platform: the PJ stands in Upkeep too, which is beside the page, and Enrich life is above it
    expect(outline(build({ rootId: PLATFORM, rowKind: 'project', groups: ['theme'] }).nodes)).not.toContain('# Upkeep (1)')
  })

  it('stand the rows tied directly to the page after the headings, the bigger first (headings, then PJs, then tasks), or before them when the rows come first', () => {
    const tasks = outline(build({ rootId: UPKEEP, rowKind: 'project', groups: ['theme'], loose: true }).nodes)
    expect(tasks).toEqual(['Deck table', 'Keep the servers'])
  })
})

describe('the rows with no value for a heading', () => {
  it('stand after the headings as lines, with no heading of "no holder" or "no state" (the one heading of none left is the label\'s)', () => {
    const holders = outline(build({ rowKind: 'project', groups: ['assignee'] }).nodes)
    expect(holders.at(-1)).toBe('Lonely')
    expect(holders.filter((line) => line.startsWith('#'))).toHaveLength(2)
    expect(holders.filter((line) => line.startsWith('# none'))).toEqual([])
    expect(outline(build({ rowKind: 'theme', groups: ['state'] }).nodes)).toEqual(['Enrich life', 'Platform', 'Upkeep'])
  })

  it('keep the heading of a task with no label inside a PJ, last', () => {
    const lines = outline(build({ rowKind: 'task', groups: ['label'] }).nodes)
    expect(lines.filter((line) => line.startsWith('# none')).length).toBe(1)
    expect(lines.findIndex((line) => line.startsWith('# none'))).toBeGreaterThan(lines.findIndex((line) => line.startsWith('# frontend')))
  })
})

describe('the columns of the table of a page', () => {
  it('leave out the PJ and the themes and milestones it stands in on the page of a PJ, for every task on it stands in the same ones', () => {
    expect(build({ rootId: DECK_TABLE }).columns).toEqual(['assignee', 'due', 'deadline', 'state', 'progress', 'marks'])
    expect(build({ rootId: DECK_TABLE, columns: ['theme', 'estimate', 'project', 'milestone', 'due'] }).columns).toEqual(['estimate', 'due'])
  })

  it('keep them on the page of a theme and of a milestone, whose rows stand in other places too', () => {
    expect(build({ rootId: UPKEEP }).columns).toEqual(build().columns)
    expect(build({ rootId: RELEASE, rowKind: 'project' }).columns).toEqual(build({ rowKind: 'project' }).columns)
  })
})

describe('the tasks that belong to no PJ in a table of PJs', () => {
  it('stand after the PJs with the sort of the face when the table asks for them, and are counted apart', () => {
    const table = build({ rowKind: 'project', loose: true })
    expect(outline(table.nodes)).toEqual(['Client app', 'Deck table', 'Lonely', 'Keep the servers'])
    expect(table.count).toBe(4)
    expect(table.looseCount).toBe(1)
    expect(outline(build({ rowKind: 'project' }).nodes)).toEqual(['Client app', 'Deck table', 'Lonely'])
  })

  it('stand after the PJs under each heading, the PJ in two themes whole under both, with no heading of "no PJ"', () => {
    const lines = outline(build({ rowKind: 'project', loose: true, groups: ['theme'], sort: [{ column: 'name', direction: 'desc' }] }).nodes)
    expect(lines).toEqual(['# Enrich life (2)', '  # Platform (2)', '    Deck table [2]', '    Client app', '# Upkeep (2)', '  Deck table [2]', '  Keep the servers', 'Lonely'])
  })
})

describe('the orders the face chooses', () => {
  it('put the rows tied directly before the headings when the face says so, and after them at first', () => {
    const book = { ...KINDS_BOOK, items: [...KINDS_ITEMS, itemRow(61, 'task', UPKEEP, 2, 'A task of Upkeep', {}), itemRow(62, 'project', ENRICH, 9, 'A PJ of Enrich', { theme_ids: [ENRICH], milestone_ids: [] })] }
    const first = outline(build({ books: [book], rowKind: 'project', loose: true, groups: ['theme'] }).nodes)
    expect(first.indexOf('# Platform (2)')).toBeLessThan(first.indexOf('  A PJ of Enrich'))
    const rows = outline(build({ books: [book], rowKind: 'project', loose: true, groups: ['theme'], insideOrder: 'rows' }).nodes)
    expect(rows.indexOf('  A PJ of Enrich')).toBeLessThan(rows.indexOf('  # Platform (2)'))
  })

  it('put the headings of labels by name, or the label with the most open tasks first, the "no label" heading always last', () => {
    const names = (labelOrder) => outline(build({ groups: ['project'], labelOrder }).nodes).filter((line) => line.startsWith('  # ')).map((line) => line.replace(/^ {2}# (.*) \(\d+\)$/, '$1'))
    expect(names('name')).toEqual(['backend', 'frontend', 'none'])
    expect(names('open')).toEqual(['frontend', 'backend', 'none'])
  })
})
