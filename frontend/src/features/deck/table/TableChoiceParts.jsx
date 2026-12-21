// The parts of the face that choose how the table is laid out: the kind of row it lists, the headings (stacked, strongest outermost), the order (stacked, strongest first) and the columns it shows. Each is a block with
// its heading; the choices go to the display state (displayState.js), which the table reads.

import { chooseDisplay } from '../displayState.js'
import { Radio } from './FaceInputs.jsx'
import StackEditor from './StackEditor.jsx'
import { addSort, effectiveSort, moveSort, removeSort, sortChoices, turnSort } from './tableSort.js'
import { ASC, COLUMNS, GROUP_KINDS, ROW_KINDS, groupFits, isSaidByHeadings, shownColumns, wantedColumns } from './viewShape.js'

/** The kind of row the table lists. A heading that does not fit the new kind (a PJ heading over PJs) is taken out with it. */
export function RowKindPart({ display, t }) {
  const choose = (rowKind) => chooseDisplay({ rowKind, tableGroup: display.tableGroup.filter((group) => groupFits(group, rowKind)) })
  return (
    <div className="deck-display-part" data-part="row_kind" data-testid="deck-view-row-kind-part">
      <strong>{t('deck.view_row_kind')}</strong>
      {ROW_KINDS.map((kind) => <Radio key={kind} name="deck-view-row-kind" value={kind} checked={display.rowKind === kind} onChange={choose} testId={`deck-view-row-kind-${kind}`}>{t(`deck.view_row_kind_${kind}`)}</Radio>)}
      <span className="deck-display-note">{t('deck.view_row_kind_note')}</span>
    </div>
  )
}

/** The headings, outermost first. A task is never a heading, and a kind of row can only be headed by the kinds above it (and a theme by a theme, a milestone by a milestone). */
export function GroupPart({ display, t }) {
  const groups = display.tableGroup.filter((group) => groupFits(group, display.rowKind))
  const put = (next) => chooseDisplay({ tableGroup: next })
  const choices = GROUP_KINDS.filter((group) => groupFits(group, display.rowKind) && !groups.includes(group)).map((group) => ({ id: group, label: t(`deck.view_group_${group}`) }))
  return (
    <div className="deck-display-part" data-part="group" data-testid="deck-view-group-part">
      <strong>{t('deck.view_group')}</strong>
      <StackEditor
        items={groups.map((group) => ({ id: group, label: t(`deck.view_group_${group}`) }))}
        choices={choices}
        addLabel={t('deck.view_stack_add')}
        emptyLabel={t('deck.view_group_none')}
        testId="deck-view-group"
        onAdd={(group) => put([...groups, group])}
        onRemove={(at) => put(groups.filter((_, place) => place !== at))}
        onMove={(from, to) => { const next = [...groups]; const [moved] = next.splice(from, 1); next.splice(to, 0, moved); put(next) }}
        t={t}
      />
      <span className="deck-display-note">{t('deck.view_group_note')}</span>
    </div>
  )
}

/** The order of the table, strongest first; the headings of the table press the same. */
export function TableSortPart({ display, t }) {
  const { tableSort } = display
  const groups = display.tableGroup.filter((group) => groupFits(group, display.rowKind))
  const working = effectiveSort(tableSort, shownColumns({ columns: display.columns, rowKind: display.rowKind, groups }), display.rowKind)
  const put = (next) => chooseDisplay({ tableSort: next })
  return (
    <>
      <StackEditor
        items={tableSort.map((part) => ({ id: part.column, label: t(`deck.view_column_${part.column}`), directionLabel: t(part.direction === ASC ? 'deck.view_sort_asc' : 'deck.view_sort_desc'), muted: working.includes(part) ? undefined : t('deck.view_sort_muted') }))}
        choices={sortChoices(tableSort).map((column) => ({ id: column, label: t(`deck.view_column_${column}`) }))}
        addLabel={t('deck.view_stack_add')}
        emptyLabel={t('deck.view_sort_none')}
        testId="deck-view-sort"
        onAdd={(column) => put(addSort(tableSort, column))}
        onRemove={(at) => put(removeSort(tableSort, at))}
        onMove={(from, to) => put(moveSort(tableSort, from, to))}
        onTurn={(at) => put(turnSort(tableSort, at))}
        t={t}
      />
      <span className="deck-display-note">{t('deck.view_sort_note')}</span>
    </>
  )
}

/** The columns the table shows. The column of the row kind (its title column) and the ones the headings say are not offered. "Back to the first columns" lets the row kind and the headings choose again. */
export function ColumnsPart({ display, t }) {
  const wanted = wantedColumns(display.columns)
  const groups = display.tableGroup.filter((group) => groupFits(group, display.rowKind))
  const toggle = (column, checked) => chooseDisplay({ columns: COLUMNS.filter((one) => (one === column ? checked : wanted.includes(one))) })
  return (
    <div className="deck-display-part" data-part="columns" data-testid="deck-view-columns-part">
      <strong>{t('deck.view_columns')}</strong>
      {COLUMNS.map((column) => {
        const own = column === display.rowKind
        const said = isSaidByHeadings(column, groups)
        return (
          <label key={column} className="deck-display-check">
            <input type="checkbox" checked={!own && wanted.includes(column)} disabled={own || said} onChange={(event) => toggle(column, event.target.checked)} data-testid={`deck-view-column-${column}`} />
            {t(`deck.view_column_${column}`)}
            {own && <span className="deck-display-note"> {t('deck.view_column_own')}</span>}
            {said && <span className="deck-display-note"> {t('deck.view_column_said')}</span>}
          </label>
        )
      })}
      <button type="button" className="deck-choice" disabled={display.columns === null} onClick={() => chooseDisplay({ columns: null })} data-testid="deck-view-columns-first">{t('deck.view_columns_first')}</button>
      <span className="deck-display-note">{t('deck.view_columns_note')}</span>
    </div>
  )
}
