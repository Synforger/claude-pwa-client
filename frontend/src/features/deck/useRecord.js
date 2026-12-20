// The record of one row, read when the sheet opens and again when the row changes (its `updated_at` moves with every change a write makes): `{ status, events, log }`
// (`log` the entries of its `log.md`) with `status` `loading` until the first answer, then `ready`, or `failed` when the read did not go through.

import { useEffect, useState } from 'react'
import { fetchRecord } from './deckApi.js'

const NO_EVENTS = []
const NO_LOG = []

/** @param {{ book: string, id: number }} row @param {string | null | undefined} changedAt what tells the row changed, so that its record is read again */
export function useRecord({ book, id }, changedAt) {
  const [answer, setAnswer] = useState({ key: '', status: 'loading', events: NO_EVENTS, log: NO_LOG })
  const key = `${book}:${id}`

  useEffect(() => {
    const abort = new AbortController()
    fetchRecord({ book, id }, abort.signal).then(
      (body) => !abort.signal.aborted && setAnswer({ key, status: 'ready', events: body.events, log: body.work_log ?? NO_LOG }),
      (error) => !abort.signal.aborted && error?.name !== 'AbortError' && setAnswer({ key, status: 'failed', events: NO_EVENTS, log: NO_LOG }),
    )
    return () => abort.abort()
  }, [book, id, key, changedAt])

  // An answer of another row is not this row's: the sheet opened on a new row waits for its own.
  return answer.key === key ? answer : { key, status: 'loading', events: NO_EVENTS, log: NO_LOG }
}
