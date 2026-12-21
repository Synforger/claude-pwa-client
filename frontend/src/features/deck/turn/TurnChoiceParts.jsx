// The parts of the face that choose how "your turn" is laid out: the headings (stacked, strongest outermost), the order (stacked, strongest first) and the columns it shows. The same blocks as the task table's face
// (table/TableChoiceParts.jsx) over the three choices of this table; what is chosen goes to the display state (displayState.js), which the table reads.

import { chooseDisplay } from '../displayState.js'
import StackEditor from '../table/StackEditor.jsx'
import { addSort, moveSort, removeSort, turnSort } from '../table/tableSort.js'
import { ASC, GROUP_KINDS, isSaidByHeadings } from '../table/viewShape.js'
import { turnSortChoices } from './turnSort.js'
import { TURN_COLUMNS, wantedTurnColumns } from './turnShape.js'

/** The headings, outermost first. A row that waits can be headed by the places above it, its holder, its state, the band of its day and a label. */
export function TurnGroupPart({ display, t }) {
  const groups = display.turnGroup
  const put = (next) => chooseDisplay({ turnGroup: next })
  const choices = GROUP_KINDS.filter((group) => !groups.includes(group)).map((group) => ({ id: group, label: t(`deck.view_group_${group}`) }))
  return (
    <div className="deck-display-part" data-part="group" data-testid="deck-turn-group-part">
      <strong>{t('deck.view_group')}</strong>
      <StackEditor
        items={groups.map((group) => ({ id: group, label: t(`deck.view_group_${group}`) }))}
        choices={choices}
        addLabel={t('deck.view_stack_add')}
        emptyLabel={t('deck.view_group_none')}
        testId="deck-turn-group"
        onAdd={(group) => put([...groups, group])}
        onRemove={(at) => put(groups.filter((_, place) => place !== at))}
        onMove={(from, to) => { const next = [...groups]; const [moved] = next.splice(from, 1); next.splice(to, 0, moved); put(next) }}
        t={t}
      />
      <span className="deck-display-note">{t('deck.view_group_note')}</span>
    </div>
  )
}

/** The order of the rows, strongest first; the headings of the table press the same. */
export function TurnSortPart({ display, t }) {
  const sort = display.turnSort
  const put = (next) => chooseDisplay({ turnSort: next })
  const label = (column) => t(`deck.turn_sort_${column}`)
  return (
    <div className="deck-display-part" data-part="sort" data-testid="deck-turn-sort-part">
      <strong>{t('deck.view_sort')}</strong>
      <StackEditor
        items={sort.map((part) => ({ id: part.column, label: label(part.column), directionLabel: t(part.direction === ASC ? 'deck.view_sort_asc' : 'deck.view_sort_desc') }))}
        choices={turnSortChoices(sort).map((column) => ({ id: column, label: label(column) }))}
        addLabel={t('deck.view_stack_add')}
        emptyLabel={t('deck.view_sort_none')}
        testId="deck-turn-sort"
        onAdd={(column) => put(addSort(sort, column))}
        onRemove={(at) => put(removeSort(sort, at))}
        onMove={(from, to) => put(moveSort(sort, from, to))}
        onTurn={(at) => put(turnSort(sort, at))}
        t={t}
      />
      <span className="deck-display-note">{t('deck.turn_sort_note')}</span>
    </div>
  )
}

/** The columns the table shows. The ones the headings say are not offered. "Back to the first columns" lets the table choose again. */
export function TurnColumnsPart({ display, t }) {
  const wanted = wantedTurnColumns(display.turnColumns)
  const toggle = (column, checked) => chooseDisplay({ turnColumns: TURN_COLUMNS.filter((one) => (one === column ? checked : wanted.includes(one))) })
  return (
    <div className="deck-display-part" data-part="columns" data-testid="deck-turn-columns-part">
      <strong>{t('deck.view_columns')}</strong>
      {TURN_COLUMNS.map((column) => {
        const said = isSaidByHeadings(column, display.turnGroup)
        return (
          <label key={column} className="deck-display-check">
            <input type="checkbox" checked={wanted.includes(column)} disabled={said} onChange={(event) => toggle(column, event.target.checked)} data-testid={`deck-turn-column-${column}`} />
            {t(`deck.turn_column_${column}`)}
            {said && <span className="deck-display-note"> {t('deck.view_column_said')}</span>}
          </label>
        )
      })}
      <button type="button" className="deck-choice" disabled={display.turnColumns === null} onClick={() => chooseDisplay({ turnColumns: null })} data-testid="deck-turn-columns-first">{t('deck.view_columns_first')}</button>
      <span className="deck-display-note">{t('deck.view_columns_note')}</span>
    </div>
  )
}
