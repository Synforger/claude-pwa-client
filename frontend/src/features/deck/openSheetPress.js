// Where a press on a row's title in the gantt or the kanban goes, decided in one place: a goal, a project or a milestone goes to its page; a task, a request or a subtask goes
// to the page of its parent project with the sheet of the row open over it. Called by the gantt's titles and the kanban's cards and bands.

import { openPage, openRowOnPage } from './pages/pageState.js'

const PAGE_KINDS = { goal: 'goal', project: 'project', milestone: 'milestone' }

/**
 * Where a row's title leads.
 * @param {{ level: string }} item
 * @returns {'goal' | 'project' | 'milestone' | 'row'} the kind of page it opens, `row` for a row that has no page of its own
 */
export const pressKindOf = (item) => PAGE_KINDS[item.level] ?? 'row'

/** Press a row's title: its page for a goal, a project or a milestone, the sheet of the row on its project's page for any other. */
export function pressRow(item) {
  const kind = pressKindOf(item)
  if (kind === 'row') openRowOnPage(item)
  else openPage({ kind, book: item.book, id: item.id })
}
