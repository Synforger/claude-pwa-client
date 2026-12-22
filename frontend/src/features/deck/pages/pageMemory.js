// What this device remembers of how pages were seen: for each kind of page (a theme, a PJ, a milestone) the view it was last seen in (table, kanban or gantt), and for each of the nine groups ("the kind of page × the
// view") the form it was last seen in. A form is kept in the form a preset keeps a view (`presetShape.js`) and is taken back only when it still is one. Kept on the device (`lsGet`), written on every change of a page's
// view and read when a page opens. No screen, no request. Used by `usePageView.js`.

import { lsGet, lsSet } from '../../../_common/storage.js'
import { appliedOfPreset, presetViewOf } from '../table/presetShape.js'
import { KINDS } from '../table/viewShape.js'

const MEMORY_KEY = 'cpc_deck_page_memory'

const read = () => {
  const saved = lsGet(MEMORY_KEY, null)
  return { views: saved?.views && typeof saved.views === 'object' ? saved.views : {}, forms: saved?.forms && typeof saved.forms === 'object' ? saved.forms : {} }
}

/** The view a kind of page was last seen in, null when it was not seen yet. */
export function lastViewOf(pageKind) {
  const view = read().views[pageKind]
  return KINDS.includes(view) ? view : null
}

/** Keep the view a kind of page is seen in now. */
export function rememberView(pageKind, view) {
  const kept = read()
  if (kept.views[pageKind] !== view) lsSet(MEMORY_KEY, { ...kept, views: { ...kept.views, [pageKind]: view } })
}

/** The form a group was last seen in, as `applyForm` puts it back; null when it was not seen yet or what was kept is no view. */
export function lastFormOf(pageKind, view) {
  return appliedOfPreset(read().forms[`${pageKind}:${view}`])
}

/** Keep the form a group is seen in now (the kind, the split and the choices of the face, as the stores hold them). */
export function rememberForm(pageKind, view, form) {
  const kept = read()
  lsSet(MEMORY_KEY, { ...kept, forms: { ...kept.forms, [`${pageKind}:${view}`]: presetViewOf(form) } })
}
