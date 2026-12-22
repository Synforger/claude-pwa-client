// The nine groups a page's view is kept for ("the kind of page × the view") and the first form of each: the screen word the presets and their default are kept under, and the form a page opens in when no preset is
// the default and the device has none used last. A theme's page heads its tasks by theme, a milestone's lists its PJs headed by milestone, a PJ's lists its tasks with no heading (the operator's own default).
// The choices not named here are the table's first ones (`DEFAULT_TABLE_VIEW`). No screen, no request. Used by `usePageView.js` and `PageRowsView.jsx`.

import { DEFAULT_OPEN_LEVELS } from '../boardData.js'
import { NO_SPLIT } from '../splitScope.js'
import { MILESTONE, PROJECT, TASK, THEME } from '../table/rowRelations.js'
import { DEFAULT_TABLE_VIEW } from '../table/viewShape.js'

/** The word each kind of page (the `kind` of `pageState.js`) goes by in a screen word. */
const WORD_OF_PAGE = Object.freeze({ goal: 'theme', project: 'project', milestone: 'milestone' })

/** The first form of each kind of page: the kind of row it lists and what it heads them by. */
const FIRST_OF_PAGE = Object.freeze({
  goal: Object.freeze({ rowKind: TASK, tableGroup: Object.freeze([THEME]) }),
  milestone: Object.freeze({ rowKind: PROJECT, tableGroup: Object.freeze([MILESTONE]) }),
  project: Object.freeze({ rowKind: TASK, tableGroup: Object.freeze([]) }),
})

/**
 * The screen word the presets of one group are kept under (`page-<theme|project|milestone>-<table|kanban|gantt>`, the words `backend/deck/store/view_presets.py` knows).
 * @param {string} pageKind `goal`, `project` or `milestone`
 * @param {string} view `table`, `kanban` or `gantt`
 */
export const pageScreenOf = (pageKind, view) => `page-${WORD_OF_PAGE[pageKind]}-${view}`

/**
 * The first form of a group, in the form `applyForm` puts back (the kind, the split and the choices of the face).
 * @param {string} pageKind `goal`, `project` or `milestone`
 * @param {string} view `table`, `kanban` or `gantt`
 */
export function firstFormOf(pageKind, view) {
  const first = FIRST_OF_PAGE[pageKind]
  return {
    kind: view,
    split: NO_SPLIT,
    display: { ...DEFAULT_TABLE_VIEW, rowKind: first.rowKind, tableGroup: [...first.tableGroup], groupChosen: true, showSubtasks: false, openLevels: DEFAULT_OPEN_LEVELS },
  }
}
