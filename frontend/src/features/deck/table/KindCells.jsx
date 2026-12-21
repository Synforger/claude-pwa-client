// The cells of the columns that stand for a kind of row: for a kind above the row, the rows it stands in (the themes of a PJ, the milestones it works toward), as tags, one for each place, two lines at most then "N more",
// each with the way up through its own kind in small type before it; for a kind below the row, how many of them are under it with how many are done, which a press opens as a list under the row.

import { openRowTarget } from './openRowTarget.js'
import PathText from './PathText.jsx'
import { useTableBook } from './TableContext.js'

/** The places a cell lists before it says "N more". */
const PLACES_SHOWN = 2

const TONE_OF_KIND = { theme: 'goal', milestone: 'milestone', project: 'project', task: 'task' }

/** The tag of a row: its title, pressed to open the row, in the colour of its kind. */
export function Chip({ item, kind }) {
  return <button type="button" className={`deck-table-chip deck-table-chip-${TONE_OF_KIND[kind]}`} onClick={() => openRowTarget(item)} data-testid="deck-table-chip" data-row-id={item.id}>{item.title}</button>
}

/** @param {{ row: object, kind: string }} props the rows of `kind` the row stands in */
export function PlacesCell({ row, kind }) {
  const { t, wayOf } = useTableBook()
  const places = row.places[kind]
  return (
    <div className="deck-table-cell deck-table-places" data-column={kind} data-label={t(`deck.table_column_${kind}`)}>
      {places.slice(0, PLACES_SHOWN).map((place) => (
        <div key={place.id} className="deck-table-place" data-testid="deck-table-place">
          <PathText way={wayOf(place)} t={t} />
          <Chip item={place} kind={kind} />
        </div>
      ))}
      {places.length > PLACES_SHOWN && (
        <span className="deck-table-more" title={places.slice(PLACES_SHOWN).map((place) => place.title).join(', ')} data-testid="deck-table-more">{t('deck.table_place_more', { count: places.length - PLACES_SHOWN })}</span>
      )}
    </div>
  )
}

/** The number of the rows of `kind` under the row, with how many of them are done; a press opens the list (`onToggle`), pressed again shuts it. */
export function BelowCell({ row, kind, open, onToggle }) {
  const { t } = useTableBook()
  const under = row.below[kind] ?? []
  const done = under.filter((item) => item.state === 'done').length
  return (
    <div className="deck-table-cell" data-column={kind} data-label={t(`deck.table_column_${kind}`)}>
      {under.length === 0
        ? <span className="deck-table-none" data-testid="deck-table-below-none">—</span>
        : <button type="button" className="deck-table-below-button" aria-expanded={open} onClick={onToggle} data-testid="deck-table-below">{t('deck.table_below', { count: under.length, done })}</button>}
    </div>
  )
}

/** The list the count of a kind opens under a row: each row of the kind with the mark of its state, its title pressed to open it. */
export function BelowList({ items, kind }) {
  const { t } = useTableBook()
  return (
    <ul className="deck-table-below-list" data-testid="deck-table-below-list" data-kind={kind}>
      {items.map((item) => (
        <li key={item.id} className={item.state === 'done' || item.state === 'cancelled' ? 'deck-table-closed' : undefined}>
          <span className="deck-table-below-mark" aria-hidden="true">{item.state === 'done' ? '✓' : item.state === 'cancelled' ? '✕' : '○'}</span>
          <button type="button" className="deck-table-title-button" onClick={() => openRowTarget(item)}>{item.title}</button>
          {item.state === 'done' && <span className="deck-table-below-state">{t('deck.state_done')}</span>}
        </li>
      ))}
    </ul>
  )
}
