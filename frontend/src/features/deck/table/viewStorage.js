// The view a page keeps (the kind, the filters, the order, the headings, the hidden columns, how done rows show), by the key of the page: `book:<books>` for the seat of the tasks and the page key
// of the pages (`item:<book>:<id>`). Read when the page opens and written by "save this view for this page" of the face. It is kept on this device until the view door of the backend is in
// (`GET`/`PUT /deck/operator/views/{page_key}`); the two functions here are the one place that changes then.

import { LS_DECK_VIEWS } from '../../../_common/constants.js'
import { lsGet, lsSet } from '../../../_common/storage.js'
import { ALL } from '../splitScope.js'

const isRecord = (value) => !!value && typeof value === 'object' && !Array.isArray(value)

/** The key of the seat of the tasks: it stands over the books the split lets through, so it is named by the books step (`book:all`, `book:personal`, `book:company`). */
export const seatPageKey = (split) => `book:${split.kind === ALL ? 'all' : split.kind}`

/** The view saved for a page, null when none is. */
export function readSavedView(pageKey) {
  const saved = lsGet(LS_DECK_VIEWS, null)
  return isRecord(saved) && isRecord(saved[pageKey]) ? saved[pageKey] : null
}

// TODO: send the view with `PUT /deck/operator/views/{page_key}` and read it with `GET` once the view door is in; keep this device copy only for a read that fails
/** Keep `view` (the form `savedViewOf` makes) as the view of a page. */
export function writeSavedView(pageKey, view) {
  const saved = lsGet(LS_DECK_VIEWS, null)
  lsSet(LS_DECK_VIEWS, { ...(isRecord(saved) ? saved : {}), [pageKey]: view })
}
