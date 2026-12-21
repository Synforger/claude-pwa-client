// The way up to a row of a table's cell or title, in small type before it: "Enrich life › Platform". It shows the first and the last of a way longer than three (counting the row itself) with "…" between, and
// the "…" opens the whole way when it is pressed. A row on the way is pressed to open it.

import { useState } from 'react'
import { openRowTarget } from './openRowTarget.js'

const SHOWN_AT_MOST = 3

/** @param {{ way: object[], t: Function }} props `way` is the rows above the one the text stands before, the highest first (the row itself is not in it) */
export default function PathText({ way, t }) {
  const [open, setOpen] = useState(false)
  if (way.length === 0) return null
  const folded = !open && way.length + 1 > SHOWN_AT_MOST
  const shown = folded ? [way[0], null, way[way.length - 1]] : way
  return (
    <span className="deck-table-way" data-testid="deck-table-way">
      {shown.map((row) => (
        row === null
          ? <span key="more" className="deck-table-way-step"><button type="button" className="deck-table-way-more" title={t('deck.table_way_open')} onClick={() => setOpen(true)} data-testid="deck-table-way-more">…</button>{' › '}</span>
          : <span key={row.id} className="deck-table-way-step"><button type="button" className="deck-table-way-button" onClick={() => openRowTarget(row)}>{row.title}</button>{' › '}</span>
      ))}
    </span>
  )
}
