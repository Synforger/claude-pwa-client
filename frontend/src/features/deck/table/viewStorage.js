// The view a page keeps (the kind, the filters, the order, the headings, the hidden columns, how done rows show, which kinds of row open at first, requests as cards), by the key of the page:
// `book:<book>` for the page of a book and `item:<book>:<id>` for the page of a row. The backend keeps it (`GET`/`PUT /deck/operator/views/{page_key}`), so another device opens the page in the same form.
// Read when the page opens and written by "save this view for this page" of the face.

import { fetchView, putView } from '../deckApi.js'

/**
 * The view saved for a page, null when none is saved or it cannot be read (the page then opens in the form it has).
 * @param {string} pageKey
 * @param {AbortSignal} [signal]
 */
export async function readSavedView(pageKey, signal) {
  try {
    const { view } = await fetchView(pageKey, signal)
    return view?.saved ? view : null
  } catch {
    return null
  }
}

/** Keep `view` (the form `savedViewOf` makes) as the view of a page; a refusal or a failure is thrown as `DeckApiError`. */
export async function writeSavedView(pageKey, view) {
  await putView(pageKey, view)
}
