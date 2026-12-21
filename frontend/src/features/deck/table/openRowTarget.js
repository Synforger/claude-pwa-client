// Where a press on a goal, a project or a milestone of the table goes, and on a task or a request: the page of a goal, a project or a milestone, the sheet of a task or a request. The page is
// the pages' (`openPage` of pages/pageState.js); until that is in, a goal, a project and a milestone open the sheet of the row too, and this is the one place that says so.

import { openRow } from '../sheetState.js'

const PAGE_LEVELS = new Set(['goal', 'project', 'milestone'])

/** Whether a row has a page of its own. */
export const hasPage = (item) => PAGE_LEVELS.has(item.level)

/**
 * Open a row where the operator reads it: its page when it has one, else its sheet.
 * @param {{ book: string, id: number, level: string, machine?: string | null, open_url?: string | null }} item
 */
export function openRowTarget(item) {
  // TODO: call `openPage({ kind: item.level, book: item.book, id: item.id })` of pages/pageState.js once the pages are in, for a row with a page
  openRow(item)
}
