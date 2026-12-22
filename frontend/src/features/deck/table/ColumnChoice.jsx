// The columns a table shows, as the list of the face: the ones it draws first, left to right from the top (each with ▲▼ that move it), then the ones it does not draw. A check puts a column last or takes it out. The face of the
// table of the tasks (TableChoiceParts.jsx) and the face of "your turn" (turn/TurnChoiceParts.jsx) hold their columns in this list.

import { moveColumn, toggleColumn } from './columnOrder.js'

/**
 * @param {{ all: string[], wanted: string[], stateOf: (column: string) => { own?: boolean, said?: boolean, page?: boolean }, labelOf: (column: string) => string, testPrefix: string, onChange: (next: string[]) => void, t: Function }} props
 *   `wanted` is the list the choice holds (its order is the order of the table), `stateOf` says which columns the table cannot draw: the one of its own row kind (`own`), the ones its headings say (`said`) and the ones its page says (`page`)
 */
export default function ColumnChoice({ all, wanted, stateOf, labelOf, testPrefix, onChange, t }) {
  const drawn = wanted.filter((column) => all.includes(column) && !stateOf(column).own && !stateOf(column).said && !stateOf(column).page)
  const left = all.filter((column) => !drawn.includes(column))
  const check = (column, checked, disabled) => (
    <input type="checkbox" checked={checked} disabled={disabled} onChange={(event) => onChange(toggleColumn(wanted, column, event.target.checked))} data-testid={`${testPrefix}-${column}`} />
  )
  return (
    <>
      {drawn.map((column, at) => (
        <div key={column} className="deck-column-row" data-testid={`${testPrefix}-row`} data-id={column}>
          <label className="deck-display-check">{check(column, true, false)}{labelOf(column)}</label>
          <button type="button" className="deck-choice" disabled={at === 0} aria-label={t('deck.view_column_left')} onClick={() => onChange(moveColumn(wanted, drawn, at, at - 1))} data-testid={`${testPrefix}-${column}-up`}>▲</button>
          <button type="button" className="deck-choice" disabled={at === drawn.length - 1} aria-label={t('deck.view_column_right')} onClick={() => onChange(moveColumn(wanted, drawn, at, at + 1))} data-testid={`${testPrefix}-${column}-down`}>▼</button>
        </div>
      ))}
      {left.map((column) => {
        const { own, said, page } = stateOf(column)
        return (
          <label key={column} className="deck-display-check">
            {check(column, !own && wanted.includes(column), Boolean(own || said || page))}
            {labelOf(column)}
            {own && <span className="deck-display-note"> {t('deck.view_column_own')}</span>}
            {said && <span className="deck-display-note"> {t('deck.view_column_said')}</span>}
            {page && <span className="deck-display-note"> {t('deck.view_column_page')}</span>}
          </label>
        )
      })}
    </>
  )
}
