// The parts of the face of the "Display ▾" button of a page that shows rows (ViewFace.jsx), each a block with its heading: the four filters, the order (the columns of the table, up to two; the order of the
// brothers for the tree, the kanban and the gantt), the headings, the hidden columns, how done rows show, whether requests are rows, provisional and cancelled rows, and which kinds of row are open at first.

import { DEFAULT_OPEN_LEVELS } from '../boardData.js'
import { chooseDisplay, chooseOpen, useDisplay } from '../displayState.js'
import { ORDERS, LIST } from '../sortData.js'
import { chooseTreeOrder, useSortState } from '../sortState.js'
import SplitBar from '../SplitBar.jsx'
import { setSortAt } from './tableSort.js'
import { ASC, CLOSED_MODES, DESC, GROUPS, HIDEABLE_COLUMNS, MAX_SORT, SORT_COLUMNS } from './viewShape.js'

const OPEN_KINDS = Object.keys(DEFAULT_OPEN_LEVELS)

function Check({ checked, onChange, testId, children }) {
  return (
    <label className="deck-display-check">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} data-testid={testId} />
      {children}
    </label>
  )
}

function Radio({ name, value, checked, onChange, testId, children }) {
  return (
    <label className="deck-display-check">
      <input type="radio" name={name} value={value} checked={checked} onChange={() => onChange(value)} data-testid={testId} />
      {children}
    </label>
  )
}

export function SplitPart({ t }) {
  return (
    <div className="deck-display-part deck-view-split" data-testid="deck-view-split-part">
      <strong>{t('deck.view_split')}</strong>
      <SplitBar t={t} testId="deck-task-split" />
    </div>
  )
}

/** The order of the table: the first and the second column, each with the way it runs; the headings of the table press the same. */
function TableSortPart({ display, t }) {
  const { tableSort } = display
  const put = (at, part) => chooseDisplay({ tableSort: setSortAt(tableSort, at, part) })
  return (
    <>
      {Array.from({ length: MAX_SORT }, (_, at) => {
        const part = tableSort[at]
        const disabled = at > 0 && !tableSort[at - 1]
        return (
          <div key={at} className="deck-view-sort-line">
            <span className="deck-view-key">{t(at === 0 ? 'deck.view_sort_first' : 'deck.view_sort_second')}</span>
            <select value={part?.column ?? ''} disabled={disabled} onChange={(event) => put(at, event.target.value ? { column: event.target.value, direction: part?.direction ?? ASC } : null)} data-testid={`deck-view-sort-${at + 1}`}>
              <option value="">{t('deck.view_sort_none')}</option>
              {SORT_COLUMNS.map((column) => <option key={column} value={column}>{t(`deck.view_column_${column}`)}</option>)}
            </select>
            {part && (
              <button type="button" className="deck-choice" onClick={() => put(at, { ...part, direction: part.direction === ASC ? DESC : ASC })} data-testid={`deck-view-sort-${at + 1}-direction`}>
                {t(part.direction === ASC ? 'deck.view_sort_asc' : 'deck.view_sort_desc')}
              </button>
            )}
          </div>
        )
      })}
      <span className="deck-display-note">{t('deck.view_sort_note')}</span>
    </>
  )
}

/** The order the three other views draw their brothers by (one choice, as the bar of the kanban and the gantt had). */
function TreeOrderPart({ t }) {
  const { list_tree: tree } = useSortState()
  return (
    <select value={tree.order} onChange={(event) => chooseTreeOrder(event.target.value)} data-testid="deck-task-order">
      {ORDERS[LIST].map((value) => <option key={value} value={value}>{t(`deck.sort_order_${value}`)}</option>)}
    </select>
  )
}

export function SortPart({ isTable, display, t }) {
  return (
    <div className="deck-display-part" data-testid="deck-view-sort-part">
      <strong>{t(isTable ? 'deck.view_sort' : 'deck.task_order')}</strong>
      {isTable ? <TableSortPart display={display} t={t} /> : <TreeOrderPart t={t} />}
    </div>
  )
}

export function GroupPart({ display, t }) {
  return (
    <div className="deck-display-part" data-testid="deck-view-group-part">
      <strong>{t('deck.view_group')}</strong>
      {GROUPS.map((value) => <Radio key={value} name="deck-view-group" value={value} checked={display.tableGroup === value} onChange={(group) => chooseDisplay({ tableGroup: group })} testId={`deck-view-group-${value}`}>{t(`deck.view_group_${value}`)}</Radio>)}
      <span className="deck-display-note">{t('deck.view_group_note')}</span>
    </div>
  )
}

export function HiddenColumnsPart({ display, t }) {
  const toggle = (column, hide) => chooseDisplay({ hiddenColumns: HIDEABLE_COLUMNS.filter((one) => (one === column ? hide : display.hiddenColumns.includes(one))) })
  return (
    <div className="deck-display-part" data-testid="deck-view-hidden-part">
      <strong>{t('deck.view_hidden')}</strong>
      {HIDEABLE_COLUMNS.map((column) => <Check key={column} checked={display.hiddenColumns.includes(column)} onChange={(hide) => toggle(column, hide)} testId={`deck-view-hide-${column}`}>{t(`deck.view_column_${column}`)}</Check>)}
      <span className="deck-display-note">{t('deck.view_hidden_note')}</span>
    </div>
  )
}

export function ClosedPart({ display, t }) {
  return (
    <div className="deck-display-part" data-testid="deck-view-closed-part">
      <strong>{t('deck.view_closed')}</strong>
      {CLOSED_MODES.map((mode) => <Radio key={mode} name="deck-view-closed" value={mode} checked={display.closedMode === mode} onChange={(closedMode) => chooseDisplay({ closedMode })} testId={`deck-view-closed-${mode}`}>{t(`deck.view_closed_${mode}`)}</Radio>)}
      <span className="deck-display-note">{t('deck.view_closed_note')}</span>
    </div>
  )
}

export function RequestsPart({ display, t }) {
  return (
    <div className="deck-display-part" data-testid="deck-view-requests-part">
      <strong>{t('deck.view_requests')}</strong>
      <Check checked={display.showRequests} onChange={(showRequests) => chooseDisplay({ showRequests })} testId="deck-view-requests">{t('deck.view_requests_rows')}</Check>
    </div>
  )
}

export function KeptPart({ display, t }) {
  return (
    <div className="deck-display-part" data-testid="deck-view-kept-part">
      <strong>{t('deck.view_kept')}</strong>
      <Check checked={display.showProvisional} onChange={(showProvisional) => chooseDisplay({ showProvisional })} testId="deck-task-provisional">{t('deck.view_show_provisional')}</Check>
      <Check checked={display.showCancelled} onChange={(showCancelled) => chooseDisplay({ showCancelled })} testId="deck-view-cancelled">{t('deck.view_show_cancelled')}</Check>
    </div>
  )
}

export function OpenPart({ t }) {
  const { openLevels, showSubtasks } = useDisplay()
  return (
    <div className="deck-display-part" data-testid="deck-view-open-part">
      <strong>{t('deck.display_open')}</strong>
      {OPEN_KINDS.map((kind) => <Check key={kind} checked={openLevels[kind]} onChange={(checked) => chooseOpen(kind, checked)} testId={`deck-open-${kind}`}>{t(`deck.display_open_${kind}`)}</Check>)}
      <span className="deck-display-note">{t('deck.view_kanban_only')}</span>
      <Check checked={showSubtasks} onChange={(checked) => chooseDisplay({ showSubtasks: checked })} testId="deck-task-subtasks">{t('deck.kanban_show_subtasks')}</Check>
    </div>
  )
}
