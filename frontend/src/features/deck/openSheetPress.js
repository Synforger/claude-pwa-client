// Where a press on a row's title in the gantt or the kanban goes, decided in one place: a goal, a project or a milestone goes to its page; a task, a request or a subtask goes
// to the page of its parent project with the sheet of the row open over it. Called by the gantt's titles and the kanban's cards and bands.
// The pages are the unit D's (`pages/pageState.js`: `openPage`, `openRowOnPage`). They are not in this branch yet, so the two doors below stand in for them with the sheet this screen has
// today; when `pageState.js` has come in, the two doors are replaced by those two names and nothing else of this file changes.

import { openRow } from './sheetState.js'

const PAGE_KINDS = { goal: 'goal', project: 'project', milestone: 'milestone' }

/**
 * Where a row's title leads.
 * @param {{ level: string }} item
 * @returns {'goal' | 'project' | 'milestone' | 'row'} the kind of page it opens, `row` for a row that has no page of its own
 */
export const pressKindOf = (item) => PAGE_KINDS[item.level] ?? 'row'

// TODO: replace with `openPage({ kind: pressKindOf(item), book: item.book, id: item.id })` of pages/pageState.js when the unit D has come in
const openPageNow = (item) => openRow(item)

// TODO: replace with `openRowOnPage(item)` of pages/pageState.js when the unit D has come in
const openRowOnPageNow = (item) => openRow(item)

/** Press a row's title: its page for a goal, a project or a milestone, the sheet of the row on its project's page for any other. */
export function pressRow(item) {
  if (pressKindOf(item) === 'row') openRowOnPageNow(item)
  else openPageNow(item)
}
