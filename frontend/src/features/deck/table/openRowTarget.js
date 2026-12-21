// Where a press on a row of the table goes: a goal, a project or a milestone to its page, a task or a request to its sheet over the page of its project (a row of another machine to its page in that
// machine's client). The way is the pages' (`openRowOnPage` of pages/pageState.js); this is the one place the table asks it.

import { openRowOnPage } from '../pages/pageState.js'

const PAGE_LEVELS = new Set(['goal', 'project', 'milestone'])

/** Whether a row has a page of its own. */
export const hasPage = (item) => PAGE_LEVELS.has(item.level)

/**
 * Open a row where the operator reads it: its page when it has one, else its sheet over the page of its project.
 * @param {{ book: string, id: number, level: string, parent_id?: number | null, machine?: string | null, open_url?: string | null }} item
 */
export const openRowTarget = (item) => openRowOnPage(item)
